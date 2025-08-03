from django.urls import path
from . import views
from django.views.generic import RedirectView

urlpatterns = [
    path('', RedirectView.as_view(pattern_name='connexion', permanent=False)),
    path('inscription/', views.inscription, name='inscription'),
    path('connexion/', views.connexion, name='connexion'),
    path('deconnexion/', views.deconnexion, name='deconnexion'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('profil/<int:user_id>/', views.profil, name='profil'),
    path('connexion/client/', views.connexion_client, name='connexion_client'),
    path('utilisateurs/', views.liste_utilisateurs, name='liste_utilisateurs'),
    path('consommation/', views.consommation, name='consommation'),
    path('consommation/client/', views.consommation_client, name='consommation_client'),
    path('dashboard/client/', views.dashboard_client, name='dashboard_client'),
    path('paiements/', views.paiements, name='paiements'),
    path('parametres/', views.parametres_systeme, name='parametres_systeme'),
    path('agences-carte/', views.agences_carte, name='agences_carte'),
    path('changer-mot-de-passe/', views.changer_mot_de_passe, name='changer_mot_de_passe'),
    path('deconnexion/', views.deconnexion_admin, name='deconnexion'),  # Pour les admins
    path('deconnexion-client/', views.deconnexion_client, name='deconnexion_client'),  # Pour les clients
    path('client/', views.connexion_client, name='client'),
    path('simuler-paiement-mobile-money/', views.simuler_paiement_mobile_money, name='simuler_paiement_mobile_money'),
]