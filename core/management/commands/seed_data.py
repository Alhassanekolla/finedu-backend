from django.core.management.base import BaseCommand
from core.models import Language, Category, Course, Lesson, Quiz, Badge

class Command(BaseCommand):
    help = 'Peupler la base de données avec des données initiales pour le hackathon'

    def handle(self, *args, **options):
        self.stdout.write('Début du peuplement des données...')
        
        # Création des langues
        languages_data = [
            {'name': 'Français', 'code': 'fr', 'flag_emoji': '🇫🇷'},
            {'name': 'Soussou', 'code': 'sus', 'flag_emoji': '🇬🇳'},
            {'name': 'Maninka', 'code': 'man', 'flag_emoji': '🇬🇳'},
            {'name': 'Poular', 'code': 'pul', 'flag_emoji': '🇬🇳'},
        ]
        
        for lang_data in languages_data:
            lang, created = Language.objects.get_or_create(
                code=lang_data['code'],
                defaults=lang_data
            )
            if created:
                self.stdout.write(f'Langue créée: {lang.name}')
        
        # Création des catégories
        categories_data = [
            {'name': 'Budget', 'description': 'Gestion du budget familial', 'icon': 'fas fa-chart-pie', 'color': 'blue'},
            {'name': 'Épargne', 'description': 'Stratégies d\'épargne', 'icon': 'fas fa-piggy-bank', 'color': 'green'},
            {'name': 'Crédit', 'description': 'Comprendre le crédit', 'icon': 'fas fa-hand-holding-usd', 'color': 'purple'},
        ]
        
        for cat_data in categories_data:
            cat, created = Category.objects.get_or_create(
                name=cat_data['name'],
                defaults=cat_data
            )
            if created:
                self.stdout.write(f'Catégorie créée: {cat.name}')
        
        # Création des badges
        badges_data = [
            {'name': 'Premier Pas', 'description': 'Compléter votre première leçon', 'icon': 'fas fa-play-circle', 'color': 'blue', 'criteria_type': 'course_completed', 'criteria_value': 1},
            {'name': 'Quiz Master', 'description': 'Réussir votre premier quiz', 'icon': 'fas fa-check-circle', 'color': 'green', 'criteria_type': 'quiz_perfect', 'criteria_value': 1},
            {'name': 'Étudiant Assidu', 'description': 'Compléter 5 leçons', 'icon': 'fas fa-graduation-cap', 'color': 'gold', 'criteria_type': 'course_completed', 'criteria_value': 5},
        ]
        
        for badge_data in badges_data:
            badge, created = Badge.objects.get_or_create(
                name=badge_data['name'],
                defaults=badge_data
            )
            if created:
                self.stdout.write(f'Badge créé: {badge.name}')
        
        self.stdout.write(
            self.style.SUCCESS('✅ Données initiales créées avec succès!')
        )