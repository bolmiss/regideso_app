from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import AuthenticationForm
from .models import Profile, Quartier, Solde, ParametresSysteme
import re

class InscriptionForm(forms.ModelForm):
    # Champ pour le mot de passe (non stocké en clair)
    password = forms.CharField(widget=forms.PasswordInput, label="Mot de passe")
    password_confirm = forms.CharField(widget=forms.PasswordInput, label="Confirmer le mot de passe")

    class Meta:
        model = User
        fields = ["username", "email", "password"]

    def clean_username(self):
        username = self.cleaned_data.get("username")
        # Vérifie la longueur
        if not (4 <= len(username) <= 20):
            raise forms.ValidationError("Le nom d'utilisateur doit contenir entre 4 et 20 caractères.")
        # Vérifie les caractères autorisés
        if not re.match(r'^[A-Za-z0-9_-]+$', username):
            raise forms.ValidationError("Le nom d'utilisateur ne doit contenir que des lettres, chiffres, tirets ou underscores (_ ou -).")
        return username

    def clean_password(self):
        password = self.cleaned_data.get("password")
        # Vérifie la longueur
        if len(password) < 8:
            raise forms.ValidationError("Le mot de passe doit contenir au moins 8 caractères.")
        # Vérifie la complexité
        if not re.search(r'[A-Z]', password):
            raise forms.ValidationError("Le mot de passe doit contenir au moins une majuscule.")
        if not re.search(r'[a-z]', password):
            raise forms.ValidationError("Le mot de passe doit contenir au moins une minuscule.")
        if not re.search(r'[0-9]', password):
            raise forms.ValidationError("Le mot de passe doit contenir au moins un chiffre.")
        if not re.search(r'[^A-Za-z0-9]', password):
            raise forms.ValidationError("Le mot de passe doit contenir au moins un caractère spécial.")
        return password

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        password_confirm = cleaned_data.get("password_confirm")
        # Vérifie que les deux mots de passe correspondent
        if password and password_confirm and password != password_confirm:
            raise forms.ValidationError("Les mots de passe ne correspondent pas.")
        return cleaned_data

    def save(self, commit=True):
        # On utilise la méthode set_password pour hasher le mot de passe
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password"])
        if commit:
            user.save()
        return user

class ConnexionForm(AuthenticationForm):
    # Formulaire de connexion standard basé sur AuthenticationForm
    username = forms.CharField(label="Nom d'utilisateur")
    password = forms.CharField(widget=forms.PasswordInput, label="Mot de passe")
    
    def clean(self):
        cleaned_data = super().clean()
        username = cleaned_data.get('username')
        password = cleaned_data.get('password')
        
        if username and password:
            from django.contrib.auth import authenticate
            user = authenticate(username=username, password=password)
            if user is not None:
                # Vérifier que l'utilisateur a le rôle 'admin'
                if hasattr(user, 'profile') and user.profile.role != 'admin':
                    raise forms.ValidationError("Accès refusé. Cette interface est réservée aux administrateurs. Les clients doivent utiliser l'interface client.")
                
                # Vérifier que l'utilisateur est actif
                if not user.is_active:
                    raise forms.ValidationError("Ce compte est désactivé. Contactez l'administrateur.")
        
        return cleaned_data

class ConnexionClientForm(forms.Form):
    client_id = forms.CharField(label="ID client", max_length=30)
    password = forms.CharField(widget=forms.PasswordInput, label="Mot de passe")

    def clean(self):
        cleaned_data = super().clean()
        client_id = cleaned_data.get("client_id")
        password = cleaned_data.get("password")
        from django.contrib.auth import authenticate
        # Vérifier que le client_id existe et correspond à un utilisateur avec le rôle 'utilisateur'
        try:
            profile = Profile.objects.get(client_id=client_id, role='utilisateur')
            user = profile.user
            if not user.check_password(password):
                raise forms.ValidationError("Mot de passe incorrect.")
            if not user.is_active:
                raise forms.ValidationError("Ce compte client est inactif.")
            
            # Vérification supplémentaire du rôle
            if profile.role != 'utilisateur':
                raise forms.ValidationError("Accès refusé. Cette interface est réservée aux clients.")
            
            cleaned_data['user'] = user
        except Profile.DoesNotExist:
            raise forms.ValidationError("ID client ou mot de passe invalide.")
        return cleaned_data 

class AjoutClientForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput, label="Mot de passe")
    password_confirm = forms.CharField(widget=forms.PasswordInput, label="Confirmer le mot de passe")
    client_id = forms.CharField(label="ID client", max_length=30)
    quartier = forms.CharField(label="Quartier", max_length=100, required=False)
    commune = forms.CharField(label="Commune", max_length=100, required=False)
    
    # Nouveaux champs pour les informations complètes
    nom_complet = forms.CharField(
        label="Nom complet", 
        max_length=200, 
        required=True,
        widget=forms.TextInput(attrs={'placeholder': 'Ex: Jean Pierre Mukeba'})
    )
    adresse = forms.CharField(
        label="Adresse complète", 
        widget=forms.Textarea(attrs={
            'rows': 3, 
            'placeholder': 'Quartier, avenue, numéro, etc.'
        }),
        required=False
    )
    numero_compteur = forms.CharField(
        label="Numéro de compteur", 
        max_length=50, 
        required=False,
        widget=forms.TextInput(attrs={'placeholder': 'Ex: COMP001 ou RFID123456'})
    )
    telephone = forms.CharField(
        label="Numéro de téléphone", 
        max_length=20, 
        required=False,
        widget=forms.TextInput(attrs={'placeholder': 'Ex: +243 123 456 789'})
    )
    solde_initial = forms.DecimalField(
        label="Solde initial (FC)", 
        max_digits=10, 
        decimal_places=2, 
        initial=0,
        required=False,
        widget=forms.NumberInput(attrs={'placeholder': '0'})
    )

    class Meta:
        model = User
        fields = ["username", "email"]

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        password_confirm = cleaned_data.get("password_confirm")
        if password and password_confirm and password != password_confirm:
            raise forms.ValidationError("Les mots de passe ne correspondent pas.")
        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password"])
        if commit:
            user.save()
            # On crée ou met à jour le profil avec le rôle 'utilisateur' et le client_id
            profile, created = Profile.objects.get_or_create(user=user)
            profile.role = 'utilisateur'
            profile.client_id = self.cleaned_data["client_id"]
            
            # Sauvegarder les nouveaux champs
            profile.nom_complet = self.cleaned_data.get("nom_complet")
            profile.adresse = self.cleaned_data.get("adresse")
            profile.numero_compteur = self.cleaned_data.get("numero_compteur")
            profile.telephone = self.cleaned_data.get("telephone")
            profile.solde_initial = self.cleaned_data.get("solde_initial", 0)
            
            # Créer ou récupérer le quartier
            quartier_nom = self.cleaned_data.get("quartier")
            if quartier_nom:
                quartier, created = Quartier.objects.get_or_create(nom=quartier_nom)
                profile.quartier = quartier
            
            profile.save()
            
            # Créer le solde initial si spécifié
            if profile.solde_initial > 0:
                Solde.objects.get_or_create(
                    user=user,
                    defaults={'montant': profile.solde_initial}
                )
        return user 

class RechargementSoldeForm(forms.Form):
    client_id = forms.CharField(
        label="ID Client", 
        max_length=30,
        widget=forms.TextInput(attrs={
            'placeholder': 'Ex: REG001',
            'class': 'form-control'
        })
    )
    montant = forms.DecimalField(
        label="Montant (FC)", 
        max_digits=10, 
        decimal_places=2,
        min_value=0.01,
        widget=forms.NumberInput(attrs={
            'placeholder': '0.00',
            'class': 'form-control',
            'step': '0.01'
        })
    )
    methode = forms.ChoiceField(
        label="Méthode de paiement",
        choices=[
            ('carte_prepayee', 'Carte prépayée'),
            ('especes', 'Espèces'),
            ('mobile_money', 'Mobile Money'),
            ('virement', 'Virement bancaire'),
            ('cheque', 'Chèque'),
        ],
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    
    def clean_client_id(self):
        client_id = self.cleaned_data.get('client_id')
        from .models import Profile
        try:
            Profile.objects.get(client_id=client_id, role='utilisateur')
        except Profile.DoesNotExist:
            raise forms.ValidationError("Client avec cet ID introuvable.")
        return client_id

class ParametresSystemeForm(forms.ModelForm):
    """Formulaire pour la configuration des paramètres du système"""
    
    class Meta:
        model = ParametresSysteme
        fields = [
            'prix_litre',
            'seuil_fuite_litres_par_heure',
            'seuil_fuite_pression',
            'debit_max_compteur',
            'pression_normale',
            'temps_ouverture_vanne',
            'mode_maintenance',
            'notification_email',
        ]
        widgets = {
            'prix_litre': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
                'min': '0',
                'placeholder': '0.10'
            }),
            'seuil_fuite_litres_par_heure': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.1',
                'min': '0',
                'placeholder': '50.0'
            }),
            'seuil_fuite_pression': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.1',
                'min': '0',
                'placeholder': '0.5'
            }),
            'debit_max_compteur': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.1',
                'min': '0',
                'placeholder': '100.0'
            }),
            'pression_normale': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.1',
                'min': '0',
                'placeholder': '2.0'
            }),
            'temps_ouverture_vanne': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': '1',
                'max': '60',
                'placeholder': '5'
            }),
            'mode_maintenance': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
            'notification_email': forms.EmailInput(attrs={
                'class': 'form-control',
                'placeholder': 'admin@regideso.cd'
            }),
        }
    
    def clean_prix_litre(self):
        prix = self.cleaned_data.get('prix_litre')
        if prix <= 0:
            raise forms.ValidationError("Le prix par litre doit être supérieur à 0.")
        return prix
    
    def clean_seuil_fuite_litres_par_heure(self):
        seuil = self.cleaned_data.get('seuil_fuite_litres_par_heure')
        if seuil < 0:
            raise forms.ValidationError("Le seuil de fuite ne peut pas être négatif.")
        return seuil
    
    def clean_pression_normale(self):
        pression = self.cleaned_data.get('pression_normale')
        if pression <= 0:
            raise forms.ValidationError("La pression normale doit être supérieure à 0.")
        return pression 