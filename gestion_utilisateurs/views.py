from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth.models import User
from .forms import InscriptionForm, ConnexionForm, ConnexionClientForm
from .models import Profile, ConnexionLog, Quartier, Solde, Consommation, Paiement, Anomalie
from functools import wraps
from django.db import models
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth import update_session_auth_hash
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
import json
from decimal import Decimal

# Décorateur pour restreindre l'accès aux admins uniquement
def admin_required(view_func):
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if request.user.is_authenticated and hasattr(request.user, 'profile') and request.user.profile.role == 'admin':
            return view_func(request, *args, **kwargs)
        messages.error(request, "Accès réservé aux administrateurs.")
        return redirect('dashboard')
    return _wrapped_view

# Décorateur pour restreindre l'accès à l'utilisateur lui-même ou à l'admin
def user_or_admin_required(view_func):
    @wraps(view_func)
    def _wrapped_view(request, user_id, *args, **kwargs):
        if request.user.is_authenticated:
            if request.user.profile.role == 'admin' or request.user.id == int(user_id):
                return view_func(request, user_id, *args, **kwargs)
        messages.error(request, "Accès non autorisé.")
        return redirect('dashboard')
    return _wrapped_view

# Vue d'inscription
def inscription(request):
    # Vue d'inscription pour les administrateurs uniquement
    if request.method == 'POST':
        form = InscriptionForm(request.POST)
        if form.is_valid():
            user = form.save()
            # Définir le rôle comme 'admin' pour les nouveaux comptes créés via cette vue
            profile = user.profile
            profile.role = 'admin'
            profile.save()
            
            login(request, user)
            # Log de la connexion
            ConnexionLog.objects.create(user=user, role=user.profile.role)
            messages.success(request, "Inscription administrateur réussie !")
            return redirect('dashboard')
        else:
            # Message d'échec global si le formulaire n'est pas valide
            messages.error(request, "Inscription échouée. Veuillez corriger les erreurs.")
    else:
        form = InscriptionForm()
    return render(request, 'gestion_utilisateurs/inscription.html', {'form': form})

# Vue de connexion
def connexion(request):
    # Vue de connexion pour les agents uniquement
    if request.method == 'POST':
        form = ConnexionForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            
            # Vérifier que l'utilisateur a le rôle 'admin'
            if user.profile.role != 'admin':
                messages.error(request, "Accès refusé. Cette interface est réservée aux administrateurs. Les clients doivent utiliser l'interface client.")
                return render(request, 'gestion_utilisateurs/connexion.html', {'form': form})
            
            # Vérifier que l'utilisateur est actif
            if not user.is_active:
                messages.error(request, "Ce compte est désactivé. Contactez l'administrateur.")
                return render(request, 'gestion_utilisateurs/connexion.html', {'form': form})
            
            login(request, user)
            # Log de la connexion
            ConnexionLog.objects.create(user=user, role=user.profile.role)
            messages.success(request, "Connexion administrateur réussie !")
            return redirect('dashboard')
        else:
            # Message d'échec global si le formulaire n'est pas valide
            messages.error(request, "Connexion échouée. Vérifiez vos identifiants.")
    else:
        form = ConnexionForm()
    return render(request, 'gestion_utilisateurs/connexion.html', {'form': form})

# Vue de connexion client
def connexion_client(request):
    # Vue de connexion pour les clients uniquement
    if request.method == 'POST':
        form = ConnexionClientForm(request.POST)
        if form.is_valid():
            user = form.cleaned_data['user']
            
            # Vérifier que l'utilisateur a le rôle 'utilisateur'
            if user.profile.role != 'utilisateur':
                messages.error(request, "Accès refusé. Cette interface est réservée aux clients. Les administrateurs doivent utiliser l'interface administrateur.")
                return render(request, 'gestion_utilisateurs/connexion_client.html', {'form': form})
            
            # Vérifier que l'utilisateur est actif
            if not user.is_active:
                messages.error(request, "Ce compte client est désactivé. Contactez l'administrateur.")
                return render(request, 'gestion_utilisateurs/connexion_client.html', {'form': form})
            
            login(request, user)
            # Log de la connexion
            ConnexionLog.objects.create(user=user, role=user.profile.role)
            messages.success(request, "Connexion client réussie !")
            return redirect('dashboard')
        else:
            # Message d'échec global si le formulaire n'est pas valide
            messages.error(request, "Connexion échouée. Vérifiez votre ID client et mot de passe.")
    else:
        form = ConnexionClientForm()
    return render(request, 'gestion_utilisateurs/connexion_client.html', {'form': form})

# Vue de déconnexion
def deconnexion(request):
    logout(request)
    messages.info(request, "Déconnexion réussie.")
    return redirect('connexion')

def deconnexion_admin(request):
    logout(request)
    messages.info(request, "Déconnexion réussie.")
    return redirect('connexion')  # Redirige vers la page de connexion admin

def deconnexion_client(request):
    logout(request)
    messages.info(request, "Déconnexion réussie.")
    return redirect('connexion_client')  # Redirige vers la page de connexion client

# Vue pour les clients - leur propre consommation
@login_required
def consommation_client(request):
    """
    Vue pour permettre aux clients de voir leur propre consommation
    """
    # Vérifier que l'utilisateur est un client
    if not hasattr(request.user, 'profile') or request.user.profile.role != 'utilisateur':
        messages.error(request, "Accès non autorisé.")
        return redirect('dashboard')
    
    # Récupérer les données de consommation du client
    consommations = Consommation.objects.filter(user=request.user).order_by('-date')[:10]
    
    # Récupérer le solde actuel
    try:
        solde = Solde.objects.get(user=request.user)
        montant_solde = solde.montant
    except Solde.DoesNotExist:
        montant_solde = 0
    
    # Récupérer l'historique des paiements
    paiements = Paiement.objects.filter(user=request.user).order_by('-date')[:5]
    
    # Calculer la consommation totale
    consommation_totale = Consommation.objects.filter(user=request.user).aggregate(
        total=models.Sum('litres')
    )['total'] or 0
    
    context = {
        'consommations': consommations,
        'solde': montant_solde,
        'paiements': paiements,
        'consommation_totale': consommation_totale,
        'profile': request.user.profile,
    }
    
    return render(request, 'gestion_utilisateurs/consommation_client.html', context)

@login_required
def dashboard_client(request):
    """
    Dashboard complet pour les clients avec :
    - Solde/crédit disponible
    - Consommation en temps réel
    - Historique des consommations
    - Factures et paiements
    - Alertes et notifications
    - Informations personnelles
    - Options de paiement
    - Paramètres du compte
    """
    import datetime
    
    # Vérifier que l'utilisateur est un client
    if not hasattr(request.user, 'profile') or request.user.profile.role != 'utilisateur':
        messages.error(request, "Accès non autorisé.")
        return redirect('dashboard')
    
    user = request.user
    profile = user.profile
    today = datetime.date.today()
    
    # 1. Solde/crédit disponible
    try:
        solde = Solde.objects.get(user=user)
        montant_solde = solde.montant
    except Solde.DoesNotExist:
        montant_solde = 0
    
    # 2. Consommation en temps réel (aujourd'hui)
    consommation_aujourd_hui = Consommation.objects.filter(
        user=user, 
        date=today
    ).aggregate(total=models.Sum('litres'))['total'] or 0
    
    # 3. Consommation par période
    # Cette semaine
    debut_semaine = today - datetime.timedelta(days=today.weekday())
    consommation_semaine = Consommation.objects.filter(
        user=user, 
        date__gte=debut_semaine
    ).aggregate(total=models.Sum('litres'))['total'] or 0
    
    # Ce mois
    debut_mois = today.replace(day=1)
    consommation_mois = Consommation.objects.filter(
        user=user, 
        date__gte=debut_mois
    ).aggregate(total=models.Sum('litres'))['total'] or 0
    
    # 4. Historique des consommations (7 derniers jours)
    historique_consommation = []
    for i in range(6, -1, -1):
        date = today - datetime.timedelta(days=i)
        litres = Consommation.objects.filter(user=user, date=date).aggregate(
            total=models.Sum('litres')
        )['total'] or 0
        historique_consommation.append({
            'date': date.strftime('%d/%m'),
            'litres': litres,
            'jour': date.strftime('%a')
        })
    
    # 5. Factures et paiements
    paiements = Paiement.objects.filter(user=user).order_by('-date')[:10]
    
    # Calculer le total des paiements
    total_paiements = Paiement.objects.filter(user=user).aggregate(
        total=models.Sum('montant')
    )['total'] or 0
    
    # 6. Consommation totale
    consommation_totale = Consommation.objects.filter(user=user).aggregate(
        total=models.Sum('litres')
    )['total'] or 0
    
    # 7. Alertes et notifications (simulées pour l'instant)
    alertes = []
    
    # Alerte si consommation anormale (plus de 500L par jour)
    if consommation_aujourd_hui > 500:
        alertes.append({
            'type': 'warning',
            'message': f'Consommation élevée aujourd\'hui: {consommation_aujourd_hui}L',
            'icone': '⚠️'
        })
    
    # Alerte si solde faible
    if montant_solde < 1000:
        alertes.append({
            'type': 'danger',
            'message': f'Solde faible: {montant_solde} FC',
            'icone': '💰'
        })
    
    # 8. Informations personnelles
    infos_personnelles = {
        'nom_complet': profile.nom_complet or user.username,
        'client_id': profile.client_id or 'Non assigné',
        'adresse': profile.adresse or 'Non renseignée',
        'quartier': profile.quartier.nom if profile.quartier else 'Non renseigné',
        'numero_compteur': profile.numero_compteur or 'Non renseigné',
        'telephone': profile.telephone or 'Non renseigné',
        'email': user.email,
        'date_inscription': user.date_joined.strftime('%d/%m/%Y'),
        'derniere_connexion': user.last_login.strftime('%d/%m/%Y %H:%M') if user.last_login else 'Jamais'
    }
    
    # 9. Statistiques pour graphiques
    stats = {
        'solde': montant_solde,
        'consommation_aujourd_hui': consommation_aujourd_hui,
        'consommation_semaine': consommation_semaine,
        'consommation_mois': consommation_mois,
        'consommation_totale': consommation_totale,
        'total_paiements': total_paiements,
        'nb_paiements': paiements.count(),
        'nb_alertes': len(alertes)
    }
    
    context = {
        'stats': stats,
        'historique_consommation': historique_consommation,
        'paiements': paiements,
        'alertes': alertes,
        'infos_personnelles': infos_personnelles,
        'profile': profile,
        'user': user
    }
    
    return render(request, 'gestion_utilisateurs/dashboard_client.html', context)

# Tableau de bord (dashboard) protégé
@login_required
def dashboard(request):
    """
    Vue principale du dashboard :
    - Redirige les clients vers leur dashboard spécifique
    - Affiche le dashboard admin pour les administrateurs
    """
    # Rediriger les clients vers leur dashboard spécifique
    if hasattr(request.user, 'profile') and request.user.profile.role == 'utilisateur':
        return redirect('dashboard_client')
    
    # Dashboard pour les administrateurs
    import datetime
    today = datetime.date.today()  # Date du jour
    current_month = today.month    # Mois courant
    

    
    # Statistiques principales
    utilisateurs_actifs = Profile.objects.filter(user__is_active=True).count()
    consommation_jour = Consommation.objects.filter(date=today).aggregate(total=models.Sum('litres'))['total'] or 0
    revenus_mois = Paiement.objects.filter(date__month=current_month).aggregate(total=models.Sum('montant'))['total'] or 0
    nb_alertes = Anomalie.objects.filter(date__month=current_month).count()

    # Liste des utilisateurs pour le tableau
    profils = Profile.objects.select_related('user', 'quartier').all()
    utilisateurs = []
    for profil in profils:
        user = profil.user
        solde = 0
        try:
            solde_obj = Solde.objects.get(user=user)
            solde = solde_obj.montant
        except Solde.DoesNotExist:
            pass
        utilisateurs.append({
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'quartier': profil.quartier.nom if profil.quartier else '-',
            'solde': solde,
        })

    # Anomalies récentes (5 dernières)
    anomalies = Anomalie.objects.order_by('-date')[:5]

    # Alertes récentes (à adapter selon ton modèle d'alerte)
    alertes = []  # À remplacer par la récupération réelle des alertes si tu as un modèle

    # Données pour le graphique (exemple : consommation par jour sur 7 jours)
    labels = []
    data = []
    for i in range(6, -1, -1):
        day = today - datetime.timedelta(days=i)
        labels.append(day.strftime('%a %d/%m'))
        total = Consommation.objects.filter(date=day).aggregate(total=models.Sum('litres'))['total'] or 0
        data.append(float(total))

    stats = {
        'utilisateurs_actifs': utilisateurs_actifs,
        'consommation_jour': consommation_jour,
        'revenus_mois': revenus_mois,
        'nb_alertes': nb_alertes,
        'debit': 1.23,  # Valeur simulée
        'pression': 1.05,  # Valeur simulée
        'fuite': 'Aucune',  # Valeur simulée
        'electrovanne': 'Ouvert',  # Valeur simulée
        'labels': labels,
        'data': data,
    }

    return render(request, 'gestion_utilisateurs/dashboard.html', {
        'stats': stats,
        'utilisateurs': utilisateurs,
        'anomalies': anomalies,
        'alertes': alertes,
    })

# Vue pour voir/modifier son propre profil (ou par admin)
@login_required
@user_or_admin_required
def profil(request, user_id):
    user = get_object_or_404(User, id=user_id)
    if request.method == 'POST':
        form = InscriptionForm(request.POST, instance=user)
        if form.is_valid():
            form.save()
            messages.success(request, "Profil mis à jour.")
            return redirect('dashboard')
    else:
        form = InscriptionForm(instance=user)
    return render(request, 'gestion_utilisateurs/profil.html', {'form': form, 'user_obj': user})

@login_required
@admin_required
def liste_utilisateurs(request):
    """
    Vue pour afficher la liste de tous les utilisateurs avec :
    - nom d'utilisateur
    - ID (user.id)
    - quartier
    - solde prépayé
    - consommation totale (somme des litres)
    """
    # Récupère tous les profils utilisateurs
    profils = Profile.objects.select_related('user', 'quartier').all()
    # Prépare la liste enrichie pour le template
    utilisateurs = []
    for profil in profils:
        user = profil.user
        # Récupère le solde (ou 0 si non défini)
        solde = 0
        try:
            solde_obj = Solde.objects.get(user=user)
            solde = solde_obj.montant
        except Solde.DoesNotExist:
            pass
        # Calcule la consommation totale
        consommation_totale = Consommation.objects.filter(user=user).aggregate(total=models.Sum('litres'))['total'] or 0
        utilisateurs.append({
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'role': profil.role,
            'quartier': profil.quartier.nom if profil.quartier else '-',
            'solde': solde,
            'consommation': consommation_totale,
        })
    return render(request, 'gestion_utilisateurs/liste_utilisateurs.html', {'utilisateurs': utilisateurs}) 
# vue consommation
@login_required
@admin_required
def consommation(request):
    """
    Vue pour afficher la page de gestion des clients avec :
    - Formulaire d'ajout de client
    - Liste des clients avec leurs consommations
    - Statistiques des clients
    """
    from .forms import AjoutClientForm
    
    # Gestion de la suppression d'un client
    if request.method == 'POST' and 'delete_client' in request.POST:
        client_id = request.POST.get('delete_client')
        try:
            user = User.objects.get(id=client_id)
            username = user.username
            user.delete()
            messages.success(request, f"Client {username} supprimé avec succès !")
            return redirect('consommation')
        except User.DoesNotExist:
            messages.error(request, "Client introuvable.")
            return redirect('consommation')
    
    # Gestion du formulaire d'ajout de client
    if request.method == 'POST' and 'add_client' in request.POST:
        form = AjoutClientForm(request.POST)
        if form.is_valid():
            user = form.save()
            messages.success(request, f"Client {user.username} créé avec succès !")
            return redirect('consommation')
        else:
            messages.error(request, "Erreur lors de la création du client. Veuillez corriger les erreurs.")
    else:
        form = AjoutClientForm()
    
    # Récupère tous les clients (utilisateurs avec rôle 'utilisateur' ET qui ont un client_id)
    profils = Profile.objects.filter(role='utilisateur', client_id__isnull=False).select_related('user', 'quartier')
    clients = []
    
    for profil in profils:
        user = profil.user
        # Récupère le solde (ou 0 si non défini)
        solde = 0
        try:
            solde_obj = Solde.objects.get(user=user)
            solde = solde_obj.montant
        except Solde.DoesNotExist:
            pass
        
        # Calcule la consommation totale
        consommation_totale = Consommation.objects.filter(user=user).aggregate(total=models.Sum('litres'))['total'] or 0
        
        clients.append({
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'client_id': profil.client_id,
            'quartier': profil.quartier.nom if profil.quartier else '-',
            'solde': solde,
            'consommation': consommation_totale,
            'actif': user.is_active,
            'derniere_connexion': user.last_login.strftime('%d/%m/%Y %H:%M') if user.last_login else 'Jamais connecté',
            # Nouvelles informations
            'nom_complet': profil.nom_complet or user.username,
            'adresse': profil.adresse or 'Non renseignée',
            'numero_compteur': profil.numero_compteur or 'Non renseigné',
            'telephone': profil.telephone or 'Non renseigné',
            'solde_initial': profil.solde_initial or 0,
        })
    
    # Debug: afficher les clients dans la console
    print(f"Nombre de clients trouvés: {len(clients)}")
    for client in clients:
        print(f"Client: {client['username']} - ID: {client['client_id']} - Quartier: {client['quartier']}")
    
    return render(request, 'gestion_utilisateurs/consommation.html', {
        'clients': clients,
        'form': form
    })

# Vue pour la gestion des paiements et soldes
@login_required
@admin_required
def paiements(request):
    """
    Vue pour afficher la page de gestion des paiements avec :
    - Rechargement de solde (carte prépayée ou manuel)
    - Historique des paiements
    - Solde restant par client
    """
    from .forms import RechargementSoldeForm
    
    # Gestion du formulaire de rechargement
    if request.method == 'POST' and 'recharger_solde' in request.POST:
        form = RechargementSoldeForm(request.POST)
        if form.is_valid():
            # Traitement du rechargement
            client_id = form.cleaned_data['client_id']
            montant = form.cleaned_data['montant']
            methode = form.cleaned_data['methode']
            
            try:
                # Trouver le client par client_id
                profil = Profile.objects.get(client_id=client_id, role='utilisateur')
                user = profil.user
                
                # Créer ou mettre à jour le solde
                solde, created = Solde.objects.get_or_create(user=user, defaults={'montant': 0})
                solde.montant += montant
                solde.save()
                
                # Créer un enregistrement de paiement
                Paiement.objects.create(
                    user=user,
                    montant=montant,
                    methode=methode,
                    litres_achetes=montant * 10  # Estimation: 1 FC = 10 litres
                )
                
                messages.success(request, f"Solde rechargé de {montant} FC pour le client {user.username}")
                return redirect('paiements')
                
            except Profile.DoesNotExist:
                messages.error(request, f"Client avec l'ID {client_id} introuvable.")
            except Exception as e:
                messages.error(request, f"Erreur lors du rechargement: {str(e)}")
        else:
            messages.error(request, "Erreur dans le formulaire de rechargement.")
    else:
        form = RechargementSoldeForm()
    
    # Récupérer tous les clients avec leurs soldes
    profils = Profile.objects.filter(role='utilisateur', client_id__isnull=False).select_related('user', 'quartier')
    clients_solde = []
    
    for profil in profils:
        user = profil.user
        # Récupérer le solde
        solde = 0
        try:
            solde_obj = Solde.objects.get(user=user)
            solde = solde_obj.montant
        except Solde.DoesNotExist:
            pass
        
        clients_solde.append({
            'id': user.id,
            'username': user.username,
            'client_id': profil.client_id,
            'nom_complet': profil.nom_complet or user.username,
            'quartier': profil.quartier.nom if profil.quartier else '-',
            'solde': solde,
            'actif': user.is_active,
        })
    
    # Récupérer l'historique des paiements (10 derniers)
    paiements = Paiement.objects.select_related('user').order_by('-date')[:10]
    
    # Statistiques des paiements
    import datetime
    today = datetime.date.today()
    current_month = today.month
    
    total_paiements_mois = Paiement.objects.filter(date__month=current_month).aggregate(total=models.Sum('montant'))['total'] or 0
    nb_paiements_mois = Paiement.objects.filter(date__month=current_month).count()
    total_soldes = sum(client['solde'] for client in clients_solde)
    nb_clients_avec_solde = len([client for client in clients_solde if client['solde'] > 0])
    
    stats = {
        'total_paiements_mois': total_paiements_mois,
        'nb_paiements_mois': nb_paiements_mois,
        'total_soldes': total_soldes,
        'nb_clients_avec_solde': nb_clients_avec_solde,
    }
    
    return render(request, 'gestion_utilisateurs/paiements.html', {
        'form': form,
        'clients_solde': clients_solde,
        'paiements': paiements,
        'stats': stats,
    })

# Vue pour les paramètres du système
@login_required
@admin_required
def parametres_systeme(request):
    """
    Vue pour configurer les paramètres du système REGIDESO
    """
    from .forms import ParametresSystemeForm
    from .models import ParametresSysteme
    
    # Récupérer les paramètres actuels
    parametres = ParametresSysteme.get_parametres()
    
    if request.method == 'POST':
        form = ParametresSystemeForm(request.POST, instance=parametres)
        if form.is_valid():
            # Sauvegarder les paramètres
            parametres_modifies = form.save(commit=False)
            parametres_modifies.modifie_par = request.user
            parametres_modifies.save()
            
            messages.success(request, "Paramètres du système mis à jour avec succès !")
            return redirect('parametres_systeme')
        else:
            messages.error(request, "Erreur lors de la sauvegarde des paramètres. Veuillez corriger les erreurs.")
    else:
        form = ParametresSystemeForm(instance=parametres)
    
    # Statistiques du système
    stats = {
        'nb_clients': Profile.objects.filter(role='utilisateur').count(),
        'nb_anomalies': Anomalie.objects.count(),
        'total_consommation': Consommation.objects.aggregate(total=models.Sum('litres'))['total'] or 0,
        'total_paiements': Paiement.objects.aggregate(total=models.Sum('montant'))['total'] or 0,
    }
    
    return render(request, 'gestion_utilisateurs/parametres_systeme.html', {
        'form': form,
        'parametres': parametres,
        'stats': stats,
    })

def agences_carte(request):
    return render(request, 'gestion_utilisateurs/agences_carte.html')

@login_required
def changer_mot_de_passe(request):
    if request.method == 'POST':
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)  # Garde l'utilisateur connecté
            messages.success(request, 'Votre mot de passe a été modifié avec succès.')
            return redirect('dashboard_client')
        else:
            messages.error(request, 'Veuillez corriger les erreurs ci-dessous.')
    else:
        form = PasswordChangeForm(request.user)
    return render(request, 'gestion_utilisateurs/changer_mot_de_passe.html', {'form': form})

@login_required
@csrf_exempt
def simuler_paiement_mobile_money(request):
    if request.method == 'POST':
        data = json.loads(request.body)
        numero = data.get('numero')
        montant = Decimal(str(data.get('montant')))
        user = request.user
        # Enregistrer le paiement
        Paiement.objects.create(
            user=user,
            montant=montant,
            methode='mobile_money',
            litres_achetes=montant * 10  # ou autre logique
        )
        # Mettre à jour le solde du client
        from .models import Solde
        solde, created = Solde.objects.get_or_create(user=user, defaults={'montant': 0})
        solde.montant += montant
        solde.save()
        return JsonResponse({'success': True})
    return JsonResponse({'success': False}, status=400)



