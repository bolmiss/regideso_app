from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

# Définition des choix possibles pour le rôle utilisateur
ROLE_CHOICES = [
    ('admin', 'Administrateur'),
    ('utilisateur', 'Utilisateur'),
]

class Profile(models.Model):
    # Lien OneToOne avec le modèle User natif de Django
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    # Champ role avec choix restreints
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='utilisateur')
    # Champ optionnel pour l'identifiant client (utilisé uniquement pour les clients)
    client_id = models.CharField(max_length=30, unique=True, null=True, blank=True, help_text="Identifiant unique fourni par la REGIDESO pour les clients")
    # Lien vers le quartier de l'utilisateur
    quartier = models.ForeignKey('Quartier', on_delete=models.SET_NULL, null=True, blank=True, help_text="Quartier de résidence de l'utilisateur")

    # Nouveaux champs pour les informations complètes du client
    nom_complet = models.CharField(max_length=200, blank=True, null=True, help_text="Nom complet du client")
    adresse = models.TextField(blank=True, null=True, help_text="Adresse complète (quartier, avenue, numéro, etc.)")
    numero_compteur = models.CharField(max_length=50, blank=True, null=True, help_text="Numéro de compteur ou ID unique (RFID)")
    telephone = models.CharField(max_length=20, blank=True, null=True, help_text="Numéro de téléphone du client")
    solde_initial = models.DecimalField(max_digits=10, decimal_places=2, default=0, help_text="Solde initial en FC")

    def __str__(self):
        # Affichage lisible du profil
        return f"{self.user.username} - {self.role}"

# Signal pour créer ou mettre à jour le profil à chaque création/modification d'utilisateur
@receiver(post_save, sender=User)
def create_or_update_user_profile(sender, instance, created, **kwargs):
    if created:
        # Création du profil avec le rôle par défaut 'utilisateur'
        Profile.objects.create(user=instance)
    else:
        # Mise à jour du profil existant si besoin
        instance.profile.save()

class ConnexionLog(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    role = models.CharField(max_length=20)
    date_connexion = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"{self.user.username} ({self.role}) - {self.date_connexion.strftime('%Y-%m-%d %H:%M:%S')}"

class Quartier(models.Model):
    # Nom du quartier
    nom = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.nom

class Solde(models.Model):
    # Solde prépayé lié à un utilisateur
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    montant = models.DecimalField(max_digits=10, decimal_places=2, default=0)  # en FCFA

    def __str__(self):
        return f"{self.user.username} - {self.montant} FCFA"

class Consommation(models.Model):
    # Historique de consommation d'eau
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    date = models.DateField(auto_now_add=True)
    litres = models.DecimalField(max_digits=10, decimal_places=2)  # Quantité consommée ce jour-là
    debit = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)  # L/min
    pression = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)  # bar

    def __str__(self):
        return f"{self.user.username} - {self.date} : {self.litres} L"

class Paiement(models.Model):
    # Historique des recharges
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    date = models.DateTimeField(auto_now_add=True)
    montant = models.DecimalField(max_digits=10, decimal_places=2)  # en FCFA
    methode = models.CharField(max_length=50, default='especes')  # Méthode de paiement
    litres_achetes = models.DecimalField(max_digits=10, decimal_places=2, default=0)  # Quantité d'eau achetée

    def __str__(self):
        return f"{self.user.username} - {self.montant} FCFA le {self.date.strftime('%Y-%m-%d')}"

class Anomalie(models.Model):
    # Journal des anomalies détectées
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    date = models.DateTimeField(auto_now_add=True)
    type = models.CharField(max_length=100)  # Ex : fuite, pression basse, etc.
    description = models.TextField()
    service_desactive = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.type} - {self.user.username if self.user else 'Général'} - {self.date.strftime('%Y-%m-%d %H:%M')}" 

class ParametresSysteme(models.Model):
    """Modèle pour stocker les paramètres du système REGIDESO"""
    
    # Tarification
    prix_litre = models.DecimalField(
        max_digits=8, 
        decimal_places=2, 
        default=0.10,
        help_text="Prix en FC par litre d'eau"
    )
    
    # Seuils d'alerte pour fuites
    seuil_fuite_litres_par_heure = models.DecimalField(
        max_digits=8, 
        decimal_places=2, 
        default=50.0,
        help_text="Seuil d'alerte fuite en litres par heure"
    )
    seuil_fuite_pression = models.DecimalField(
        max_digits=6, 
        decimal_places=2, 
        default=0.5,
        help_text="Seuil d'alerte pression basse en bar"
    )
    
    # Configuration vanne et compteur
    debit_max_compteur = models.DecimalField(
        max_digits=8, 
        decimal_places=2, 
        default=100.0,
        help_text="Débit maximum du compteur en L/min"
    )
    pression_normale = models.DecimalField(
        max_digits=6, 
        decimal_places=2, 
        default=2.0,
        help_text="Pression normale du réseau en bar"
    )
    temps_ouverture_vanne = models.IntegerField(
        default=5,
        help_text="Temps d'ouverture de la vanne en secondes"
    )
    
    # Paramètres généraux
    mode_maintenance = models.BooleanField(
        default=False,
        help_text="Mode maintenance du système"
    )
    notification_email = models.EmailField(
        blank=True, 
        null=True,
        help_text="Email pour les notifications d'alerte"
    )
    
    # Métadonnées
    date_modification = models.DateTimeField(auto_now=True)
    modifie_par = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        help_text="Utilisateur qui a modifié les paramètres"
    )
    
    class Meta:
        verbose_name = "Paramètre du système"
        verbose_name_plural = "Paramètres du système"
    
    def __str__(self):
        return f"Paramètres système - Modifiés le {self.date_modification.strftime('%d/%m/%Y %H:%M')}"
    
    @classmethod
    def get_parametres(cls):
        """Récupère les paramètres actuels du système (crée si nécessaire)"""
        parametres, created = cls.objects.get_or_create(
            id=1,
            defaults={
                'prix_litre': 0.10,
                'seuil_fuite_litres_par_heure': 50.0,
                'seuil_fuite_pression': 0.5,
                'debit_max_compteur': 100.0,
                'pression_normale': 2.0,
                'temps_ouverture_vanne': 5,
                'mode_maintenance': False,
            }
        )
        return parametres