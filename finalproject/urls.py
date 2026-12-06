"""
URL configuration for finalproject project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from FinalTicketMaster import views
urlpatterns = [
    path('admin/', admin.site.urls),
    path("accounts/", include("allauth.urls")),
    path('', views.home_page, name='home'),
    path('favorite/add/', views.save_favorite, name='save_favorite'),
    path('favorite/show/', views.get_favorite_events, name='show_favorites'),
    path('search/', views.main, name='main'),
    path('group/create/', views.create_group_page, name='create_group_page'),
    path('group/join/', views.join_group_page, name='join_group_page'),
    path('group/exit/', views.exit_group, name='exit_group'),
    path('api/create-group/', views.generate_group_id, name='create_group'),
    path('join-group/', views.get_data, name='join_group'),
    path('api/<str:city>/<str:genre>', views.call_api, name='call_api'),
    path("api/room/<str:group_id>/state/", views.room_state, name="room_state"),
    path("api/trivia/<str:group_id>/state/", views.trivia_state, name="trivia_state"),
    path("api/trivia/<str:group_id>/start/", views.start_trivia_turn, name="start_trivia_turn"),
    path("api/trivia/<str:group_id>/pick/", views.submit_trivia_pick, name="submit_trivia_pick"),
    path("trivia/", views.trivia_page, name="trivia_page"),
    path("api/accept-tos/", views.accept_tos, name="accept_tos"),
    path('delete-account/', views.delete_account, name='delete_account'),
]
