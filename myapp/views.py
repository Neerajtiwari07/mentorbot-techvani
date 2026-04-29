# ============================================================
# BASIC DJANGO & THIRD-PARTY IMPORTS
# ------------------------------------------------------------
# This section contains all core Django imports and
# third-party libraries used across the application.
# Keeping imports at the top improves readability
# and helps in debugging missing dependencies easily.
# ============================================================

from django.shortcuts import render, redirect
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from django.urls import reverse
from django.core.paginator import Paginator
from django.contrib.auth import login, logout
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.db.models import Avg, Count
from django.db import IntegrityError
from django.db.models.functions import TruncDate
from django.utils.dateparse import parse_date
from django.utils import timezone
from django.contrib.auth.decorators import login_required, user_passes_test

import csv
import re
import threading
import time
import io
import base64
import json
import schedule
from datetime import datetime
from collections import Counter
from deep_translator import GoogleTranslator

# ============================================================
# APPLICATION-SPECIFIC IMPORTS
# ------------------------------------------------------------
# These imports belong to internal Django apps.
# Models, forms, and NLP pipelines are separated
# to keep business logic modular and reusable.
# ============================================================

from .models import (
    Announcement,
    Course,
    EmailCampaign,
    EmailNotificationLog,
    Feedback,
    Student,
)
from .forms import EmailCampaignForm, FeedbackCollectionForm, StudentRegistrationForm
from .nlp.sentiment import analyze_sentiment
from .services.chatbot_query_module import process_chatbot_query
from .services.course_recommendation import recommend_courses
from .services.csv_knowledge_base import get_csv_kb_answer, get_csv_kb_rows
from .services.email_scheduler_service import process_due_email_campaigns
from .utils.email_service import get_email_configuration_status, send_bulk_plain_email
from .utils.sms_service import is_sms_configured, send_bulk_sms

THEME_STOPWORDS = {
    "the", "and", "for", "with", "this", "that", "was", "were", "are", "very", "from",
    "have", "has", "had", "you", "your", "our", "their", "they", "them", "about", "course",
    "class", "module", "mentorbot", "feedback", "after", "before", "during", "today", "just",
    "but", "not", "too", "can", "could", "would", "should", "into", "when", "where", "what",
    "why", "how", "all", "any", "some", "more", "less", "much", "many", "only", "also", "its",
    "it", "is", "am", "in", "on", "at", "to", "of", "a", "an", "be", "as", "or",
}


def _schedule_board_context():
    now = timezone.now()
    upcoming_schedules = EmailCampaign.objects.filter(
        is_active=True,
        scheduled_for__gte=now,
    ).order_by("scheduled_for")[:8]
    recent_schedules = EmailCampaign.objects.filter(
        is_active=True,
        scheduled_for__lt=now,
    ).order_by("-scheduled_for")[:6]
    return {
        "upcoming_schedules": upcoming_schedules,
        "recent_schedules": recent_schedules,
        "sms_enabled": is_sms_configured(),
    }


def About(request):
    return render(request, 'myapp/About.html')


def signup_view(request):
    form = UserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("home")
    return render(request, "myapp/signup.html", {"form": form})


def login_view(request):
    form = AuthenticationForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.get_user())
        return redirect("home")
    return render(request, "myapp/login.html", {"form": form})


def logout_view(request):
    logout(request)
    return redirect("login")

# ============================================================
# AI CHATBOT INITIALIZATION (DialoGPT)
# ------------------------------------------------------------
# The tokenizer and model are loaded once
# to avoid repeated loading on each request.
# This improves performance and response time.
# ============================================================

tokenizer = None
model = None
torch = None
_chatbot_lock = threading.Lock()

chat_history_ids = None
message_log = []


def _load_chatbot_model():
    global tokenizer, model, torch
    if tokenizer is not None and model is not None and torch is not None:
        return tokenizer, model, torch

    with _chatbot_lock:
        if tokenizer is None or model is None or torch is None:
            import torch as _torch
            from transformers import AutoModelForCausalLM, AutoTokenizer

            tokenizer = AutoTokenizer.from_pretrained("microsoft/DialoGPT-small")
            model = AutoModelForCausalLM.from_pretrained("microsoft/DialoGPT-small")
            torch = _torch

    return tokenizer, model, torch


# ============================================================
# RULE-BASED + AI HYBRID CHATBOT LOGIC
# ------------------------------------------------------------
# First, rule-based automation handles student queries.
# If no rule matches, the AI model generates a response.
# This hybrid approach ensures accuracy and flexibility.
# ============================================================

def _nlp_chat_engine(user_input):
    global chat_history_ids
    text = user_input.lower().strip()
    keywords = ["status", "registration", "fees", "fee"]

    csv_kb_reply = get_csv_kb_answer(user_input)
    if csv_kb_reply:
        try:
            hindi_reply = GoogleTranslator(source='en', target='hi').translate(csv_kb_reply)
            return f"{csv_kb_reply}\n\nHindi Translation: {hindi_reply}"
        except Exception:
            return csv_kb_reply

    if any(k in text for k in keywords):
        for student in Student.objects.all():
            if student.name.lower() in text:
                if "status" in text or "registration" in text:
                    english_reply = f"{student.name}, your registration status: {student.status}"
                elif "fees" in text or "fee" in text:
                    english_reply = f"{student.name}, Fees Paid: INR {student.fees_paid}"
                else:
                    english_reply = "Sorry, I could not understand your request."

                hindi_reply = GoogleTranslator(source='en', target='hi').translate(english_reply)
                return f"{english_reply}\n\nHindi Translation: {hindi_reply}"

        reply = "Sorry, I couldn't find that student's record."
        hindi_reply = GoogleTranslator(source='en', target='hi').translate(reply)
        return f"{reply}\n\nHindi Translation: {hindi_reply}"

    try:
        local_tokenizer, local_model, local_torch = _load_chatbot_model()
        new_input_ids = local_tokenizer.encode(user_input + local_tokenizer.eos_token, return_tensors='pt')
        bot_input_ids = new_input_ids if chat_history_ids is None else local_torch.cat([chat_history_ids, new_input_ids], dim=-1)
        attention_mask = local_torch.ones(bot_input_ids.shape, dtype=local_torch.long)

        chat_history_ids = local_model.generate(
            bot_input_ids,
            attention_mask=attention_mask,
            max_length=1000,
            pad_token_id=local_tokenizer.eos_token_id
        )

        bot_reply = local_tokenizer.decode(
            chat_history_ids[:, bot_input_ids.shape[-1]:][0],
            skip_special_tokens=True
        )
    except Exception:
        bot_reply = "I am facing temporary load issues. Please try again in a few seconds."

    return bot_reply


def chat_bot(user_input):
    global message_log
    query_result = process_chatbot_query(user_input, _nlp_chat_engine)
    if not query_result["ok"]:
        message_log.append(("System", query_result["error"]))
        return query_result["error"]

    message_log.append(("Student", query_result["query"]))
    message_log.append(("Bot", query_result["reply"]))
    return query_result["reply"]

# ============================================================
# AUTOMATED DAILY ANNOUNCEMENT SYSTEM
# ------------------------------------------------------------
# This section uses a scheduler to send
# daily announcements automatically.
# No manual intervention is required.
# ============================================================

def daily_announcement():
    msg = "Announcement: Today’s Python class starts at 9 AM."
    msg_hi = GoogleTranslator(source='en', target='hi').translate(msg)
    message_log.append(("System", f"{msg}\n\nहिंदी अनुवाद: {msg_hi}"))

def schedule_thread():
    schedule.every().day.at("08:50").do(daily_announcement)
    while True:
        schedule.run_pending()
        time.sleep(30)

_scheduler_started = False
_scheduler_lock = threading.Lock()


def ensure_scheduler_started():
    global _scheduler_started
    if _scheduler_started:
        return
    with _scheduler_lock:
        if not _scheduler_started:
            threading.Thread(target=schedule_thread, daemon=True).start()
            _scheduler_started = True


# ============================================================
# CHAT VIEW FOR UI RENDERING
# ------------------------------------------------------------
# Handles POST requests from chat UI.
# Displays conversation history in reverse order.
# ============================================================

def chat_view(request):
    ensure_scheduler_started()
    if request.method == "POST":
        chat_bot(request.POST.get("user_input"))
    return render(request, "myapp/chat_dashboard.html", {"messages": list(reversed(message_log))})


def chatbot_query_module_view(request):
    ensure_scheduler_started()
    if request.method != "POST":
        return JsonResponse({"ok": False, "error": "Use POST method."}, status=405)

    query_result = process_chatbot_query(request.POST.get("user_input"), _nlp_chat_engine)
    if not query_result["ok"]:
        return JsonResponse(query_result, status=400)

    message_log.append(("Student", query_result["query"]))
    message_log.append(("Bot", query_result["reply"]))
    return JsonResponse(query_result, status=200)


def _extract_theme_terms(queryset, limit=8):
    token_counter = Counter()
    for text in queryset.values_list("feedback_text", flat=True):
        for token in re.findall(r"[a-zA-Z']+", (text or "").lower()):
            if len(token) < 4 or token in THEME_STOPWORDS:
                continue
            token_counter[token] += 1
    return token_counter.most_common(limit)


def _export_feedback_csv(feedbacks):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="feedback_report.csv"'
    writer = csv.writer(response)
    writer.writerow(
        [
            "Student Name",
            "Email",
            "Subject",
            "Feedback Type",
            "Course Code",
            "Rating",
            "Sentiment",
            "Polarity",
            "Feedback Text",
            "Created At",
        ]
    )
    for feedback in feedbacks:
        writer.writerow(
            [
                feedback.student_name,
                feedback.student_email,
                feedback.subject,
                feedback.feedback_type,
                feedback.course_code,
                feedback.rating,
                feedback.sentiment,
                feedback.polarity,
                feedback.feedback_text,
                feedback.created_at.strftime("%Y-%m-%d %H:%M:%S"),
            ]
        )
    return response


def _build_feedback_report_context(feedbacks, start_date, end_date):
    summary = feedbacks.values("sentiment").annotate(total=Count("id"))
    type_summary = feedbacks.values("feedback_type").annotate(total=Count("id"))
    avg_rating = feedbacks.aggregate(avg=Avg("rating"))["avg"] or 0
    total_feedback = feedbacks.count()
    sentiment_counts = {"positive": 0, "negative": 0, "neutral": 0}
    sentiment_percent_map = {"positive": 0.0, "negative": 0.0, "neutral": 0.0}
    sentiment_percentages = []
    for item in summary:
        sentiment_label = (item["sentiment"] or "Neutral").strip()
        sentiment_key = sentiment_label.lower()
        sentiment_total = item["total"] or 0
        if sentiment_key not in sentiment_counts:
            sentiment_counts[sentiment_key] = 0
            sentiment_percent_map[sentiment_key] = 0.0
        sentiment_counts[sentiment_key] = sentiment_total
        percent = round((item["total"] * 100.0 / total_feedback), 2) if total_feedback else 0.0
        sentiment_percent_map[sentiment_key] = percent
        sentiment_percentages.append(
            {
                "sentiment": sentiment_label,
                "total": item["total"],
                "percent": percent,
            }
        )
    feedback_type_counts = {"enrollment": 0, "interaction": 0}
    for item in type_summary:
        key = (item.get("feedback_type") or "").lower()
        if key in feedback_type_counts:
            feedback_type_counts[key] = item.get("total") or 0

    strength_terms = _extract_theme_terms(feedbacks.filter(sentiment="Positive"))
    improvement_terms = _extract_theme_terms(feedbacks.filter(sentiment="Negative"))

    trend_rows = (
        feedbacks.annotate(day=TruncDate("created_at"))
        .values("day", "sentiment")
        .annotate(total=Count("id"))
        .order_by("day")
    )
    trend_map = {}
    for row in trend_rows:
        day_label = row["day"].strftime("%Y-%m-%d")
        sentiment_key = row["sentiment"] or "Neutral"
        if day_label not in trend_map:
            trend_map[day_label] = {"Positive": 0, "Negative": 0, "Neutral": 0}
        trend_map[day_label][sentiment_key] = row["total"]

    trend_labels = list(trend_map.keys())
    trend_positive = [trend_map[label]["Positive"] for label in trend_labels]
    trend_negative = [trend_map[label]["Negative"] for label in trend_labels]
    trend_neutral = [trend_map[label]["Neutral"] for label in trend_labels]

    return {
        "summary": summary,
        "sentiment_percentages": sentiment_percentages,
        "type_summary": type_summary,
        "sentiment_counts": sentiment_counts,
        "sentiment_percent_map": sentiment_percent_map,
        "feedback_type_counts": feedback_type_counts,
        "avg_rating": round(avg_rating, 2),
        "feedbacks": feedbacks,
        "start_date": start_date,
        "end_date": end_date,
        "strength_terms": strength_terms,
        "improvement_terms": improvement_terms,
        "total_feedback": total_feedback,
        "trend_labels_json": json.dumps(trend_labels),
        "trend_positive_json": json.dumps(trend_positive),
        "trend_negative_json": json.dumps(trend_negative),
        "trend_neutral_json": json.dumps(trend_neutral),
    }


@login_required(login_url="login")
def feedback_report(request):
    query_string = request.META.get("QUERY_STRING", "")
    target = reverse("feedback")
    if query_string:
        return redirect(f"{target}?{query_string}")
    return redirect("feedback")


@login_required(login_url="login")
def collect_feedback(request):
    feedback_form = FeedbackCollectionForm(request.POST or None)
    if request.method == "POST":
        if feedback_form.is_valid():
            feedback_text = feedback_form.cleaned_data["feedback"]
            sentiment, polarity = analyze_sentiment(feedback_text)
            Feedback.objects.create(
                student_name=feedback_form.cleaned_data["student_name"],
                student_email=feedback_form.cleaned_data["student_email"],
                subject=feedback_form.cleaned_data["subject"],
                feedback_type=feedback_form.cleaned_data["feedback_type"],
                course_code=feedback_form.cleaned_data["course_code"],
                rating=feedback_form.cleaned_data["rating"],
                feedback_text=feedback_text,
                sentiment=sentiment,
                polarity=polarity,
            )
            messages.success(request, f"Thank you. Feedback recorded. Sentiment: {sentiment}.")
            return redirect("feedback")

    feedbacks = Feedback.objects.all().order_by("-created_at")
    start_date = (request.GET.get("start_date") or "").strip()
    end_date = (request.GET.get("end_date") or "").strip()

    parsed_start = parse_date(start_date) if start_date else None
    parsed_end = parse_date(end_date) if end_date else None

    if parsed_start:
        feedbacks = feedbacks.filter(created_at__date__gte=parsed_start)
    if parsed_end:
        feedbacks = feedbacks.filter(created_at__date__lte=parsed_end)

    per_page_raw = (request.GET.get("per_page") or "10").strip()
    allowed_page_sizes = {"10", "25", "50"}
    per_page = int(per_page_raw) if per_page_raw in allowed_page_sizes else 10

    if request.GET.get("export") == "csv":
        return _export_feedback_csv(feedbacks)

    context = _build_feedback_report_context(feedbacks, start_date, end_date)
    paginator = Paginator(feedbacks, per_page)
    feedback_page = paginator.get_page(request.GET.get("page"))
    query_params = request.GET.copy()
    query_params.pop("page", None)
    context["feedback_form"] = feedback_form
    context["feedback_page"] = feedback_page
    context["query_string"] = query_params.urlencode()
    context["per_page"] = str(per_page)
    return render(request, "myapp/feedback.html", context)


@login_required(login_url="login")
@user_passes_test(lambda user: user.is_staff, login_url="login")
def admin_dashboard(request):
    summary = {
        "total_students": Student.objects.count(),
        "total_courses": Course.objects.count(),
        "total_feedback": Feedback.objects.count(),
        "total_announcements": Announcement.objects.count(),
        "total_email_campaigns": EmailCampaign.objects.count(),
    }
    recent_students = Student.objects.select_related(None).order_by("-created_at")[:8]
    recent_feedback = Feedback.objects.select_related(None).order_by("-created_at")[:8]
    recent_announcements = Announcement.objects.select_related(None).order_by("-created_at")[:8]
    return render(
        request,
        "myapp/admin_dashboard.html",
        {
            "summary": summary,
            "recent_students": recent_students,
            "recent_feedback": recent_feedback,
            "recent_announcements": recent_announcements,
            "sms_enabled": is_sms_configured(),
        },
    )


def user_interface_module(request):
    ensure_scheduler_started()
    initial_data = {
        "name": (request.GET.get("name") or "").strip(),
        "email": (request.GET.get("email") or "").strip(),
        "course": (request.GET.get("course") or "").strip(),
    }
    registration_form = StudentRegistrationForm(initial=initial_data)

    if request.method == "POST":
        form_type = request.POST.get("form_type")

        if form_type == "register":
            registration_form = StudentRegistrationForm(request.POST)
            if registration_form.is_valid():
                name = registration_form.cleaned_data["name"]
                email = registration_form.cleaned_data["email"]
                phone_number = registration_form.cleaned_data["phone_number"]
                course = registration_form.cleaned_data["course"]
                fee_total = registration_form.cleaned_data["fee_total"]
                fees_paid = registration_form.cleaned_data["fees_paid"]
                notifications_enabled = registration_form.cleaned_data["notifications_enabled"]
                course_label = (
                    Course.objects.filter(code=course).values_list("name", flat=True).first()
                    or dict(StudentRegistrationForm.COURSE_CHOICES).get(course, "Selected Course")
                )
                status = f"Registered: {course_label}"[:50]

                try:
                    Student.objects.create(
                        name=name,
                        email=email,
                        phone_number=phone_number,
                        selected_course=course,
                        status=status,
                        fee_total=fee_total,
                        fees_paid=fees_paid,
                        notifications_enabled=notifications_enabled,
                    )
                    messages.success(request, "Course registration submitted successfully.")
                    return redirect("home")
                except IntegrityError:
                    registration_form.add_error("email", "This email is already registered.")

    return render(
        request,
        "myapp/ui_module.html",
        {
            "registration_form": registration_form,
            **_schedule_board_context(),
        },
    )


@login_required(login_url="login")
def module_3_csv_knowledge_base(request):
    kb_rows = get_csv_kb_rows()
    return render(
        request,
        "myapp/module_3_csv_kb.html",
        {
            "kb_rows": kb_rows,
            "total_rows": len(kb_rows),
        },
    )


@login_required(login_url="login")
def module_6_course_recommendation(request):
    form_data = {
        "name": "",
        "email": "",
        "interests": "",
        "query_history": "",
    }
    recommendation_result = None
    recommendation_history = request.session.get("course_reco_history", [])

    if request.method == "POST":
        form_data["name"] = (request.POST.get("name") or "").strip()
        form_data["email"] = (request.POST.get("email") or "").strip()
        form_data["interests"] = (request.POST.get("interests") or "").strip()
        form_data["query_history"] = (request.POST.get("query_history") or "").strip()

        if not form_data["interests"] and not form_data["query_history"]:
            messages.error(request, "Please provide interests or recent queries to get recommendations.")
        else:
            recommendation_result = recommend_courses(
                interests=form_data["interests"],
                query_history=form_data["query_history"],
                user_email=form_data["email"],
                top_k=3,
            )
            history_entry = {
                "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "user": form_data["name"] or "Anonymous",
                "email": form_data["email"],
                "top_courses": [item["name"] for item in recommendation_result.get("recommendations", [])],
            }
            recommendation_history = [history_entry] + recommendation_history
            request.session["course_reco_history"] = recommendation_history[:10]
            request.session.modified = True

    return render(
        request,
        "myapp/module_6_course_recommendation.html",
        {
            "form_data": form_data,
            "recommendation_result": recommendation_result,
            "recommendation_history": recommendation_history[:5],
        },
    )


@login_required(login_url="login")
def module_4_data_visualization(request):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    feedbacks = Feedback.objects.all().order_by("-created_at")
    start_date = (request.GET.get("start_date") or "").strip()
    end_date = (request.GET.get("end_date") or "").strip()

    parsed_start = parse_date(start_date) if start_date else None
    parsed_end = parse_date(end_date) if end_date else None

    if parsed_start:
        feedbacks = feedbacks.filter(created_at__date__gte=parsed_start)
    if parsed_end:
        feedbacks = feedbacks.filter(created_at__date__lte=parsed_end)

    sentiment_data = feedbacks.values("sentiment").annotate(total=Count("id")).order_by("sentiment")
    sentiment_labels = [row["sentiment"] for row in sentiment_data]
    sentiment_counts = [row["total"] for row in sentiment_data]

    pie_chart = None
    if sentiment_counts:
        fig, ax = plt.subplots(figsize=(5, 4))
        ax.pie(sentiment_counts, labels=sentiment_labels, autopct="%1.1f%%", startangle=120)
        ax.set_title("Sentiment Distribution")
        buffer = io.BytesIO()
        plt.tight_layout()
        fig.savefig(buffer, format="png")
        pie_chart = base64.b64encode(buffer.getvalue()).decode()
        plt.close(fig)

    trend_rows = (
        feedbacks.annotate(day=TruncDate("created_at"))
        .values("day", "sentiment")
        .annotate(total=Count("id"))
        .order_by("day")
    )
    trend_map = {}
    for row in trend_rows:
        label = row["day"].strftime("%Y-%m-%d")
        if label not in trend_map:
            trend_map[label] = {"Positive": 0, "Negative": 0, "Neutral": 0}
        trend_map[label][row["sentiment"] or "Neutral"] = row["total"]

    trend_labels = list(trend_map.keys())
    trend_positive = [trend_map[label]["Positive"] for label in trend_labels]
    trend_negative = [trend_map[label]["Negative"] for label in trend_labels]
    trend_neutral = [trend_map[label]["Neutral"] for label in trend_labels]

    trend_chart = None
    if trend_labels:
        fig, ax = plt.subplots(figsize=(8, 4))
        ax.plot(trend_labels, trend_positive, marker="o", label="Positive", color="#198754")
        ax.plot(trend_labels, trend_negative, marker="o", label="Negative", color="#dc3545")
        ax.plot(trend_labels, trend_neutral, marker="o", label="Neutral", color="#ffc107")
        ax.set_title("Daily Sentiment Trend")
        ax.set_xlabel("Date")
        ax.set_ylabel("Feedback Count")
        ax.tick_params(axis="x", rotation=35)
        ax.legend()
        buffer = io.BytesIO()
        plt.tight_layout()
        fig.savefig(buffer, format="png")
        trend_chart = base64.b64encode(buffer.getvalue()).decode()
        plt.close(fig)

    rating_rows = (
        feedbacks.values("feedback_type")
        .annotate(avg_rating=Avg("rating"))
        .order_by("feedback_type")
    )
    rating_labels = [row["feedback_type"].title() for row in rating_rows]
    rating_values = [round(row["avg_rating"] or 0, 2) for row in rating_rows]

    rating_chart = None
    if rating_values:
        fig, ax = plt.subplots(figsize=(6, 4))
        ax.bar(rating_labels, rating_values, color=["#0d6efd", "#6f42c1"])
        ax.set_ylim(0, 5)
        ax.set_title("Average Rating by Feedback Type")
        ax.set_ylabel("Average Rating (out of 5)")
        buffer = io.BytesIO()
        plt.tight_layout()
        fig.savefig(buffer, format="png")
        rating_chart = base64.b64encode(buffer.getvalue()).decode()
        plt.close(fig)

    return render(
        request,
        "myapp/module_4_data_visualization.html",
        {
            "start_date": start_date,
            "end_date": end_date,
            "total_feedback": feedbacks.count(),
            "pie_chart": pie_chart,
            "trend_chart": trend_chart,
            "rating_chart": rating_chart,
        },
    )


@login_required(login_url="login")
@user_passes_test(lambda user: user.is_staff, login_url="login")
def module_5_email_scheduler(request):
    form = EmailCampaignForm(request.POST or None)
    email_status = get_email_configuration_status()

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "create_campaign":
            if form.is_valid():
                form.save()
                messages.success(request, "Email campaign scheduled successfully.")
                return redirect("module_5_email_scheduler")
        elif action == "run_scheduler_now":
            result = process_due_email_campaigns()
            messages.success(
                request,
                (
                    "Scheduler run complete: "
                    f"processed={result['campaigns_processed']}, "
                    f"email_sent={result['emails_sent']}, email_failed={result['emails_failed']}, "
                    f"sms_sent={result['sms_sent']}, sms_failed={result['sms_failed']}"
                ),
            )
            return redirect("module_5_email_scheduler")
        elif action == "quick_send_now":
            quick_delivery_mode = (request.POST.get("quick_delivery_mode") or "both").strip().lower()
            quick_subject = (request.POST.get("quick_subject") or "").strip() or "Quick Update from MentorBot"
            quick_message = (request.POST.get("quick_message") or "").strip() or "This is a quick notification."
            email_recipients = []
            phone_recipients = []

            if quick_delivery_mode in {"email", "both"}:
                email_recipients = list(
                    Student.objects.filter(notifications_enabled=True)
                    .exclude(email__isnull=True)
                    .exclude(email__exact="")
                    .values_list("email", flat=True)
                )
            if quick_delivery_mode in {"sms", "both"}:
                phone_recipients = list(
                    Student.objects.filter(notifications_enabled=True)
                    .exclude(phone_number__isnull=True)
                    .exclude(phone_number__exact="")
                    .values_list("phone_number", flat=True)
                )

            if not email_recipients and not phone_recipients:
                messages.error(request, "No eligible recipients found. Check student emails, phone numbers, and notification settings.")
                return redirect("module_5_email_scheduler")

            logs = []
            email_sent = 0
            email_failed = 0
            sms_sent = 0
            sms_failed = 0

            if email_recipients:
                for email, ok, error in send_bulk_plain_email(email_recipients, quick_subject, quick_message):
                    logs.append(
                        EmailNotificationLog(
                            campaign=None,
                            channel="email",
                            recipient_email=email,
                            status="sent" if ok else "failed",
                            error_message="" if ok else error,
                        )
                    )
                    if ok:
                        email_sent += 1
                    else:
                        email_failed += 1

            if phone_recipients:
                for phone_number, ok, error in send_bulk_sms(phone_recipients, quick_message):
                    logs.append(
                        EmailNotificationLog(
                            campaign=None,
                            channel="sms",
                            recipient_phone=phone_number,
                            status="sent" if ok else "failed",
                            error_message="" if ok else error,
                        )
                    )
                    if ok:
                        sms_sent += 1
                    else:
                        sms_failed += 1

            if logs:
                EmailNotificationLog.objects.bulk_create(logs)
            messages.success(
                request,
                f"Quick send complete: email_sent={email_sent}, email_failed={email_failed}, sms_sent={sms_sent}, sms_failed={sms_failed}",
            )
            return redirect("module_5_email_scheduler")

    upcoming_campaigns = EmailCampaign.objects.filter(is_sent=False, is_active=True).order_by("scheduled_for")[:10]
    logs_qs = EmailNotificationLog.objects.select_related("campaign").order_by("-sent_at")

    log_email = (request.GET.get("log_email") or "").strip()
    log_status = (request.GET.get("log_status") or "").strip().lower()
    log_start_date = (request.GET.get("log_start_date") or "").strip()
    log_end_date = (request.GET.get("log_end_date") or "").strip()

    parsed_log_start = parse_date(log_start_date) if log_start_date else None
    parsed_log_end = parse_date(log_end_date) if log_end_date else None

    if log_email:
        logs_qs = logs_qs.filter(recipient_email__icontains=log_email)
    if log_status in {"sent", "failed"}:
        logs_qs = logs_qs.filter(status=log_status)
    if parsed_log_start:
        logs_qs = logs_qs.filter(sent_at__date__gte=parsed_log_start)
    if parsed_log_end:
        logs_qs = logs_qs.filter(sent_at__date__lte=parsed_log_end)

    logs_total = logs_qs.count()
    logs_sent = logs_qs.filter(status="sent").count()
    logs_failed = logs_qs.filter(status="failed").count()
    success_rate = round((logs_sent * 100.0 / logs_total), 2) if logs_total else 0.0

    recent_logs = logs_qs[:50]

    return render(
        request,
        "myapp/module_5_email_scheduler.html",
        {
            "campaign_form": form,
            "upcoming_campaigns": upcoming_campaigns,
            "recent_logs": recent_logs,
            "logs_total": logs_total,
            "logs_sent": logs_sent,
            "logs_failed": logs_failed,
            "success_rate": success_rate,
            "log_email": log_email,
            "log_status": log_status,
            "log_start_date": log_start_date,
            "log_end_date": log_end_date,
            "email_status": email_status,
            "sms_enabled": is_sms_configured(),
        },
    )


@login_required(login_url="login")
def schedule_board(request):
    return render(request, "myapp/schedule_board.html", _schedule_board_context())
