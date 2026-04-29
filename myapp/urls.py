from django.urls import path
from . import views

urlpatterns = [
    path('', views.user_interface_module, name='home'),
    path('signup/', views.signup_view, name='signup'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('admin-dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('module-3/csv-knowledge-base/', views.module_3_csv_knowledge_base, name='module_3_csv_kb'),
    path('module-6/course-recommendation/', views.module_6_course_recommendation, name='module_6_course_recommendation'),
    path('module-4/data-visualization/', views.module_4_data_visualization, name='module_4_data_visualization'),
    path('module-5/email-scheduler/', views.module_5_email_scheduler, name='module_5_email_scheduler'),
    path('schedule/', views.schedule_board, name='schedule_board'),

    path('about/', views.About, name='about'),
    path('chat_dashboard/', views.chat_view, name='chat_dashboard'),
    path('chatbot-query/', views.chatbot_query_module_view, name='chatbot_query_module'),

    path('feedback/', views.collect_feedback, name='feedback'),
    path('feedback-report/', views.feedback_report, name='feedback_report'),
]
