from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView, TokenVerifyView
from . import views

# ============================================================================
# CONFIGURATION DU ROUTER PRINCIPAL
# ============================================================================

# Initialisation du router
router = DefaultRouter()

# === Routes pour les ViewSets (automatiques) ===

# Langues (public - lecture seule)
router.register(r'languages', views.LanguageViewSet, basename='language')

# Catégories (public - lecture seule) 
router.register(r'categories', views.CategoryViewSet, basename='category')

# Cours (public avec actions authentifiées)
router.register(r'courses', views.CourseViewSet, basename='course')

# Leçons (authentifiées)
router.register(r'lessons', views.LessonViewSet, basename='lesson')

# Quiz (authentifiées)
router.register(r'quizzes', views.QuizViewSet, basename='quiz')

# Dashboard (authentifié)
router.register(r'dashboard', views.DashboardViewSet, basename='dashboard')

# Profil (authentifié)
router.register(r'profile', views.ProfileViewSet, basename='profile')

# ============================================================================
# URLS D'AUTHENTIFICATION ET UTILISATEUR
# ============================================================================

auth_patterns = [
    # Inscription
    path('register/', views.register_view, name='register'),
    
    # Connexion
    path('login/', views.login_view, name='login'),
    
    # Déconnexion
    path('logout/', views.logout_view, name='logout'),
    
    # Rafraîchissement du token JWT
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    
    # Vérification du token JWT
    path('token/verify/', TokenVerifyView.as_view(), name='token_verify'),
    
    # Utilisateur courant
    path('me/', views.current_user_view, name='current_user'),
]

# ============================================================================
# URLS PÉDAGOGIQUES ET APPRENTISSAGE
# ============================================================================

learning_patterns = [
    # Routes automatiques du router (langues, catégories, cours, leçons, quiz, dashboard, profil)
    path('', include(router.urls)),
    
    # Recommandations personnalisées
    path('recommendations/', views.user_recommendations, name='user-recommendations'),
    
    # Classement des utilisateurs
    path('leaderboard/', views.leaderboard, name='leaderboard'),
]

# ============================================================================
# URLS DE PROGRESSION ET INTERACTIONS
# ============================================================================

progress_patterns = [
    # Progression d'un cours spécifique
    path('courses/<int:pk>/progress/', 
         views.CourseViewSet.as_view({'get': 'progress'}), 
         name='course-progress'),
    
    # S'inscrire à un cours
    path('courses/<int:pk>/enroll/', 
         views.CourseViewSet.as_view({'post': 'enroll'}), 
         name='course-enroll'),
    
    # Marquer une leçon comme complétée
    path('lessons/<int:pk>/complete/', 
         views.LessonViewSet.as_view({'post': 'mark_complete'}), 
         name='lesson-complete'),
    
    # Soumettre un quiz (via endpoint dédié)
    path('quizzes/submit/', 
         views.QuizViewSet.as_view({'post': 'submit'}), 
         name='quiz-submit'),
]

# ============================================================================
# URLS DE GESTION DU PROFIL
# ============================================================================

profile_patterns = [
    # Récupérer le profil (GET)
    path('', 
         views.ProfileViewSet.as_view({'get': 'retrieve'}), 
         name='profile-detail'),
    
    # Mettre à jour le profil (PUT/PATCH)
    path('update/', 
         views.ProfileViewSet.as_view({'put': 'update', 'patch': 'update'}), 
         name='profile-update'),
    
    # Progression détaillée
    path('progress/', 
         views.ProfileViewSet.as_view({'get': 'progress'}), 
         name='profile-progress'),
    
    # Mettre à jour les préférences
    path('preferences/', 
         views.ProfileViewSet.as_view({'post': 'update_preferences'}), 
         name='profile-preferences'),
]

# ============================================================================
# URLS SYSTÈME ET SANTÉ
# ============================================================================

system_patterns = [
    # Vérification de la santé de l'API
    path('health/', views.health_check, name='health-check'),
    
    # Endpoint racine de l'API
    path('', views.health_check, name='api-root'),
]

# ============================================================================
# URLS ADMIN ET DÉVELOPPEMENT (Protégées)
# ============================================================================

admin_patterns = [
    # Statistiques globales (admin seulement)
    path('stats/', views.admin_stats, name='admin-stats'),
]

# ============================================================================
# URLS PRINCIPALES DE L'API
# ============================================================================

urlpatterns = [
    # Authentification et gestion utilisateur
    path('auth/', include(auth_patterns)),
    
    # Apprentissage (cours, leçons, quiz, recommandations)
    path('learning/', include(learning_patterns)),
    
    # Progression et interactions utilisateur
    path('progress/', include(progress_patterns)),
    
    # Gestion du profil utilisateur
    path('user/', include(profile_patterns)),
    
    # Système et santé
    path('system/', include(system_patterns)),
    
    # Administration (protégé)
    path('admin/', include(admin_patterns)),
]

# ============================================================================
# DOCUMENTATION DES ENDPOINTS DISPONIBLES
# ============================================================================

"""
📋 RÉSUMÉ DES ENDPOINTS DISPONIBLES :

AUTHENTIFICATION (/api/auth/)
─────────────────────────────
POST   /api/auth/register/          # Inscription
POST   /api/auth/login/             # Connexion  
POST   /api/auth/logout/            # Déconnexion
POST   /api/auth/token/refresh/     # Rafraîchir token JWT
POST   /api/auth/token/verify/      # Vérifier token JWT
GET    /api/auth/me/                # Utilisateur connecté

APPRENTISSAGE (/api/learning/)
──────────────────────────────
GET    /api/learning/languages/     # Liste des langues
GET    /api/learning/categories/    # Liste des catégories
GET    /api/learning/courses/       # Liste des cours (filtres: language, category, difficulty, search)
GET    /api/learning/courses/{id}/  # Détail d'un cours avec leçons
GET    /api/learning/lessons/       # Liste des leçons
GET    /api/learning/lessons/{id}/  # Détail d'une leçon avec quiz
GET    /api/learning/quizzes/       # Liste des quiz
GET    /api/learning/dashboard/     # Tableau de bord utilisateur
GET    /api/learning/recommendations/ # Recommandations personnalisées
GET    /api/learning/leaderboard/   # Classement des utilisateurs

PROGRESSION (/api/progress/)
────────────────────────────
GET    /api/progress/courses/{id}/progress/  # Progression d'un cours
POST   /api/progress/courses/{id}/enroll/    # S'inscrire à un cours
POST   /api/progress/lessons/{id}/complete/  # Marquer une leçon comme complétée
POST   /api/progress/quizzes/submit/         # Soumettre un quiz

PROFIL (/api/user/)
────────────────────
GET    /api/user/                   # Profil utilisateur
PUT    /api/user/update/            # Mettre à jour le profil
PATCH  /api/user/update/            # Mettre à jour partiellement le profil
GET    /api/user/progress/          # Progression détaillée
POST   /api/user/preferences/       # Mettre à jour les préférences

SYSTÈME (/api/system/)
──────────────────────
GET    /api/system/health/          # Santé de l'API
GET    /api/system/                 # Racine de l'API

ACTIONS SPÉCIFIQUES SUR LES COURS (/api/learning/courses/)
──────────────────────────────────────────────────────────
POST   /api/learning/courses/{id}/enroll/    # S'inscrire
GET    /api/learning/courses/{id}/progress/  # Voir progression

ACTIONS SPÉCIFIQUES SUR LES LEÇONS (/api/learning/lessons/)
───────────────────────────────────────────────────────────
POST   /api/learning/lessons/{id}/complete/  # Marquer comme complétée

ACTIONS SPÉCIFIQUES SUR LES QUIZ (/api/learning/quizzes/)
─────────────────────────────────────────────────────────
POST   /api/learning/quizzes/submit/         # Soumettre une réponse

FILTRES DISPONIBLES :
─────────────────────
?language=fr          # Filtrer par langue
?category=budget      # Filtrer par catégorie  
?difficulty=debutant  # Filtrer par difficulté
?search=epargne       # Recherche dans titres et descriptions

PERMISSIONS :
─────────────
🔓 Public : Langues, Catégories, Liste des Cours
🔐 Authentifié : Leçons, Quiz, Dashboard, Profil, Progression
🔑 Admin : Statistiques admin
"""