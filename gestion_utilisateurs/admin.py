from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User
from .models import Profile, Quartier, Solde, Consommation, Paiement, Anomalie, ConnexionLog

# Enregistrer les modèles dans l'admin
@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'role', 'client_id', 'quartier']
    list_filter = ['role', 'quartier']
    search_fields = ['user__username', 'client_id']

@admin.register(Quartier)
class QuartierAdmin(admin.ModelAdmin):
    list_display = ['nom']
    search_fields = ['nom']

@admin.register(Solde)
class SoldeAdmin(admin.ModelAdmin):
    list_display = ['user', 'montant']
    search_fields = ['user__username']

@admin.register(Consommation)
class ConsommationAdmin(admin.ModelAdmin):
    list_display = ['user', 'litres', 'date', 'debit', 'pression']
    list_filter = ['date']
    search_fields = ['user__username']

@admin.register(Paiement)
class PaiementAdmin(admin.ModelAdmin):
    list_display = ['user', 'montant', 'date', 'litres_achetes']
    list_filter = ['date']
    search_fields = ['user__username']

@admin.register(Anomalie)
class AnomalieAdmin(admin.ModelAdmin):
    list_display = ['type', 'description', 'date', 'service_desactive']
    list_filter = ['type', 'date', 'service_desactive']
    search_fields = ['description']

@admin.register(ConnexionLog)
class ConnexionLogAdmin(admin.ModelAdmin):
    list_display = ['user', 'role', 'date_connexion']
    list_filter = ['role', 'date_connexion']
    search_fields = ['user__username'] 