from rest_framework import status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny, IsAdminUser
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import authenticate, login
from django.contrib.auth.models import User
from django.db.models import Count, Sum, Q, F
from django.utils import timezone
from datetime import timedelta
import logging

from .models import (
    Language, Category, Course, Lesson, Quiz, 
    UserProgress, UserQuizAttempt, Badge, UserBadge, UserProfile
)
from .serializers import *

# Configuration du logger
logger = logging.getLogger(__name__)

# ============================================================================
# VUES D'AUTHENTIFICATION
# ============================================================================

@api_view(['POST'])
@permission_classes([AllowAny])
def register_view(request):
    """
    Inscription d'un nouvel utilisateur
    """
    try:
        serializer = RegisterSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            
            # Générer les tokens JWT
            refresh = RefreshToken.for_user(user)
            
            logger.info(f"Nouvel utilisateur inscrit: {user.username}")
            
            return Response({
                'message': 'Utilisateur créé avec succès',
                'user': UserSerializer(user).data,
                'tokens': {
                    'refresh': str(refresh),
                    'access': str(refresh.access_token),
                }
            }, status=status.HTTP_201_CREATED)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    except Exception as e:
        logger.error(f"Erreur lors de l'inscription: {str(e)}")
        return Response(
            {'error': 'Erreur lors de la création du compte'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

@api_view(['POST'])
@permission_classes([AllowAny])
def login_view(request):
    """
    Connexion d'un utilisateur
    """
    try:
        serializer = LoginSerializer(data=request.data)
        if serializer.is_valid():
            username = serializer.validated_data['username']
            password = serializer.validated_data['password']
            
            user = authenticate(request, username=username, password=password)
            
            if user is not None:
                # Connecter l'utilisateur
                login(request, user)
                
                # Générer les tokens JWT
                refresh = RefreshToken.for_user(user)
                
                logger.info(f"Utilisateur connecté: {user.username}")
                
                return Response({
                    'message': 'Connexion réussie',
                    'user': UserSerializer(user).data,
                    'tokens': {
                        'refresh': str(refresh),
                        'access': str(refresh.access_token),
                    }
                }, status=status.HTTP_200_OK)
            else:
                logger.warning(f"Tentative de connexion échouée pour: {username}")
                return Response(
                    {'error': 'Identifiants invalides'}, 
                    status=status.HTTP_401_UNAUTHORIZED
                )
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    except Exception as e:
        logger.error(f"Erreur lors de la connexion: {str(e)}")
        return Response(
            {'error': 'Erreur lors de la connexion'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def logout_view(request):
    """
    Déconnexion de l'utilisateur
    """
    try:
        # Avec JWT, on peut blacklist le refresh token
        refresh_token = request.data.get('refresh')
        if refresh_token:
            try:
                token = RefreshToken(refresh_token)
                token.blacklist()
            except Exception as e:
                logger.warning(f"Erreur lors du blacklist du token: {str(e)}")
        
        logger.info(f"Utilisateur déconnecté: {request.user.username}")
        return Response({'message': 'Déconnexion réussie'}, status=status.HTTP_200_OK)
    
    except Exception as e:
        logger.error(f"Erreur lors de la déconnexion: {str(e)}")
        return Response(
            {'error': 'Erreur lors de la déconnexion'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def current_user_view(request):
    """
    Récupérer l'utilisateur actuellement connecté
    """
    try:
        serializer = UserSerializer(request.user)
        return Response(serializer.data)
    except Exception as e:
        logger.error(f"Erreur lors de la récupération de l'utilisateur: {str(e)}")
        return Response(
            {'error': 'Erreur lors de la récupération des données utilisateur'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

# ============================================================================
# VIEWSETS PRINCIPAUX
# ============================================================================

class LanguageViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet pour les langues (lecture seule)
    """
    queryset = Language.objects.all()
    serializer_class = LanguageSerializer
    permission_classes = [AllowAny]
    pagination_class = None

class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet pour les catégories (lecture seule)
    """
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [AllowAny]
    pagination_class = None

class CourseViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet pour les cours avec filtres et actions
    """
    serializer_class = CourseListSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        queryset = Course.objects.filter(is_active=True)
        
        # Filtrage par langue
        language = self.request.query_params.get('language')
        if language:
            queryset = queryset.filter(language__code=language)
        
        # Filtrage par catégorie
        category = self.request.query_params.get('category')
        if category:
            queryset = queryset.filter(category__name=category)
        
        # Filtrage par difficulté
        difficulty = self.request.query_params.get('difficulty')
        if difficulty:
            queryset = queryset.filter(difficulty=difficulty)
        
        # Filtrage par recherche
        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search) | 
                Q(description__icontains=search)
            )
        
        return queryset.select_related('category', 'language').prefetch_related('lessons')

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return CourseDetailSerializer
        return CourseListSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def enroll(self, request, pk=None):
        """
        S'inscrire à un cours
        """
        try:
            course = self.get_object()
            user = request.user
            
            # Vérifier si l'utilisateur est déjà inscrit
            if UserProgress.objects.filter(user=user, course=course).exists():
                return Response(
                    {'message': 'Vous êtes déjà inscrit à ce cours'}, 
                    status=status.HTTP_200_OK
                )
            
            # Créer la progression initiale
            UserProgress.objects.create(user=user, course=course)
            
            logger.info(f"Utilisateur {user.username} inscrit au cours: {course.title}")
            
            return Response(
                {'message': 'Inscription au cours réussie'}, 
                status=status.HTTP_201_CREATED
            )
        
        except Exception as e:
            logger.error(f"Erreur lors de l'inscription au cours: {str(e)}")
            return Response(
                {'error': 'Erreur lors de l\'inscription au cours'}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=True, methods=['get'], permission_classes=[IsAuthenticated])
    def progress(self, request, pk=None):
        """
        Récupérer la progression d'un cours pour l'utilisateur connecté
        """
        try:
            course = self.get_object()
            user = request.user
            
            completed_lessons = UserProgress.objects.filter(
                user=user, 
                course=course, 
                completed=True
            ).count()
            
            total_lessons = course.total_lessons
            progress_percentage = int((completed_lessons / total_lessons) * 100) if total_lessons > 0 else 0
            
            # Dernière leçon complétée
            last_completed = UserProgress.objects.filter(
                user=user, 
                course=course, 
                completed=True
            ).select_related('lesson').order_by('-updated_at').first()
            
            # Prochaine leçon
            next_lesson = None
            if last_completed and last_completed.lesson:
                next_lesson = Lesson.objects.filter(
                    course=course, 
                    order__gt=last_completed.lesson.order
                ).order_by('order').first()
            else:
                next_lesson = Lesson.objects.filter(course=course).order_by('order').first()
            
            return Response({
                'course_id': course.id,
                'course_title': course.title,
                'completed_lessons': completed_lessons,
                'total_lessons': total_lessons,
                'progress_percentage': progress_percentage,
                'last_completed_lesson': last_completed.lesson.title if last_completed else None,
                'next_lesson': LessonSerializer(next_lesson).data if next_lesson else None
            })
        
        except Exception as e:
            logger.error(f"Erreur lors de la récupération de la progression: {str(e)}")
            return Response(
                {'error': 'Erreur lors de la récupération de la progression'}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

# class LessonViewSet(viewsets.ReadOnlyModelViewSet):
#     """
#     ViewSet pour les leçons avec progression
#     """
#     queryset = Lesson.objects.filter(is_active=True).select_related('course', 'quiz')
#     serializer_class = LessonSerializer
#     permission_classes = [IsAuthenticated]

#     def get_serializer_context(self):
#         context = super().get_serializer_context()
#         context['request'] = self.request
#         return context

#     @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
#     def mark_complete(self, request, pk=None):
#         """
#         Marquer une leçon comme complétée
#         """
#         try:
#             lesson = self.get_object()
#             serializer = LessonProgressSerializer(
#                 data=request.data, 
#                 context={'request': request}
#             )
            
#             if serializer.is_valid():
#                 progress = serializer.save()
                
#                 # Vérifier les badges
#                 self._check_badges(request.user, lesson.course)
                
#                 logger.info(f"Leçon complétée: {lesson.title} par {request.user.username}")
                
#                 return Response(
#                     {'message': 'Progression sauvegardée', 'progress': UserProgressSerializer(progress).data},
#                     status=status.HTTP_200_OK
#                 )
            
#             return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
#         except Exception as e:
#             logger.error(f"Erreur lors du marquage de la leçon: {str(e)}")
#             return Response(
#                 {'error': 'Erreur lors de la sauvegarde de la progression'}, 
#                 status=status.HTTP_500_INTERNAL_SERVER_ERROR
#             )

#     def _check_badges(self, user, course):
#         """
#         Vérifier et attribuer les badges pour la progression
#         """
#         try:
#             # Badge pour première leçon complétée
#             completed_lessons = UserProgress.objects.filter(user=user, completed=True).count()
#             if completed_lessons == 1:
#                 badge, created = Badge.objects.get_or_create(
#                     criteria_type='course_completed',
#                     criteria_value=1,
#                     defaults={
#                         'name': 'Première Leçon',
#                         'description': 'Vous avez complété votre première leçon !',
#                         'icon': 'fas fa-play-circle',
#                         'color': 'blue'
#                     }
#                 )
#                 UserBadge.objects.get_or_create(user=user, badge=badge, course=course)
        
#         except Exception as e:
#             logger.error(f"Erreur lors de la vérification des badges: {str(e)}")
class LessonViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet pour les leçons avec progression
    """
    queryset = Lesson.objects.filter(is_active=True).select_related('course')
    serializer_class = LessonSerializer
    permission_classes = [IsAuthenticated]

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def mark_complete(self, request, pk=None):
        """
        Marquer une leçon comme complétée
        """
        try:
            lesson = self.get_object()
            
            # Ajouter l'ID de la leçon aux données
            request_data = request.data.copy()
            request_data['lesson_id'] = lesson.id
            
            serializer = LessonProgressSerializer(
                data=request_data, 
                context={'request': request}
            )
            
            if serializer.is_valid():
                progress = serializer.save()
                
                # Vérifier les badges
                self._check_badges(request.user, lesson.course)
                
                logger.info(f"Leçon complétée: {lesson.title} par {request.user.username}")
                
                return Response(
                    {'message': 'Progression sauvegardée', 'progress': UserProgressSerializer(progress).data},
                    status=status.HTTP_200_OK
                )
            
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        except Exception as e:
            logger.error(f"Erreur lors du marquage de la leçon: {str(e)}")
            return Response(
                {'error': 'Erreur lors de la sauvegarde de la progression'}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def _check_badges(self, user, course):
        """
        Vérifier et attribuer les badges pour la progression
        """
        try:
            # Badge pour première leçon complétée
            completed_lessons = UserProgress.objects.filter(user=user, completed=True).count()
            if completed_lessons == 1:
                badge, created = Badge.objects.get_or_create(
                    criteria_type='course_completed',
                    criteria_value=1,
                    defaults={
                        'name': 'Première Leçon',
                        'description': 'Vous avez complété votre première leçon !',
                        'icon': 'fas fa-play-circle',
                        'color': 'blue'
                    }
                )
                UserBadge.objects.get_or_create(user=user, badge=badge, course=course)
        
        except Exception as e:
            logger.error(f"Erreur lors de la vérification des badges: {str(e)}")
            
class QuizViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet pour les quiz avec soumission
    """
    queryset = Quiz.objects.all()
    serializer_class = QuizSerializer
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=['post'], permission_classes=[IsAuthenticated])
    def submit(self, request):
        """
        Soumettre une réponse à un quiz
        """
        try:
            serializer = QuizSubmissionSerializer(
                data=request.data, 
                context={'request': request}
            )
            
            if serializer.is_valid():
                attempt = serializer.save()
                
                # Vérifier si un badge doit être attribué
                self._check_quiz_badges(request.user, attempt.quiz.lesson.course, attempt.is_correct)
                
                logger.info(f"Quiz soumis par {request.user.username}: {'correct' if attempt.is_correct else 'incorrect'}")
                
                return Response({
                    'message': 'Réponse soumise avec succès',
                    'is_correct': attempt.is_correct,
                    'correct_answer': attempt.quiz.correct_answer,
                    'explanation': attempt.quiz.explanation,
                    'points_earned': attempt.quiz.points if attempt.is_correct else 0
                }, status=status.HTTP_200_OK)
            
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        except Exception as e:
            logger.error(f"Erreur lors de la soumission du quiz: {str(e)}")
            return Response(
                {'error': 'Erreur lors de la soumission du quiz'}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def _check_quiz_badges(self, user, course, is_correct):
        """
        Vérifier et attribuer les badges pour les quiz
        """
        try:
            # Badge pour premier quiz réussi
            if is_correct and UserQuizAttempt.objects.filter(user=user, is_correct=True).count() == 1:
                badge, created = Badge.objects.get_or_create(
                    criteria_type='quiz_perfect',
                    criteria_value=1,
                    defaults={
                        'name': 'Premier Quiz Réussi',
                        'description': 'Vous avez réussi votre premier quiz !',
                        'icon': 'fas fa-check-circle',
                        'color': 'green'
                    }
                )
                UserBadge.objects.get_or_create(user=user, badge=badge, course=course)
        
        except Exception as e:
            logger.error(f"Erreur lors de la vérification des badges quiz: {str(e)}")

# ============================================================================
# VUES POUR LE DASHBOARD ET PROFIL
# ============================================================================

class DashboardViewSet(viewsets.ViewSet):
    """
    ViewSet pour le tableau de bord
    """
    permission_classes = [IsAuthenticated]

    def list(self, request):
        """
        Récupérer les données du dashboard
        """
        try:
            user = request.user
            
            # Statistiques de base
            total_courses = Course.objects.filter(is_active=True).count()
            completed_courses = UserProgress.objects.filter(
                user=user, 
                completed=True
            ).values('course').distinct().count()
            
            total_lessons = Lesson.objects.filter(is_active=True).count()
            completed_lessons = UserProgress.objects.filter(
                user=user, 
                completed=True
            ).count()
            
            # Progression de la semaine
            week_ago = timezone.now() - timedelta(days=7)
            weekly_completed = UserProgress.objects.filter(
                user=user, 
                completed=True,
                updated_at__gte=week_ago
            ).count()
            weekly_progress = int((weekly_completed / total_lessons) * 100) if total_lessons > 0 else 0
            
            # XP et niveau
            total_xp = UserProgress.objects.filter(user=user).aggregate(
                total_xp=Sum('score')
            )['total_xp'] or 0
            
            current_level = user.profile.current_level
            
            # Série de jours consécutifs (simplifié)
            streak_days = self._calculate_streak(user)
            
            stats = {
                'total_courses': total_courses,
                'completed_courses': completed_courses,
                'total_lessons': total_lessons,
                'completed_lessons': completed_lessons,
                'total_xp': total_xp,
                'current_level': current_level,
                'weekly_progress': weekly_progress,
                'streak_days': streak_days
            }
            
            # Cours en cours
            in_progress_courses = UserProgress.objects.filter(
                user=user,
                completed=False
            ).select_related('course').order_by('-updated_at')[:3]
            
            # Cours recommandés (cours non commencés dans la langue préférée)
            enrolled_course_ids = UserProgress.objects.filter(user=user).values_list('course_id', flat=True)
            preferred_language = user.profile.preferred_language
            
            recommended_courses = Course.objects.filter(
                is_active=True,
                language=preferred_language
            ).exclude(
                id__in=enrolled_course_ids
            ).order_by('?')[:2]
            
            # Badges récents
            recent_badges = UserBadge.objects.filter(
                user=user
            ).select_related('badge', 'course').order_by('-awarded_at')[:4]
            
            # Activité récente
            recent_activity = UserProgress.objects.filter(
                user=user,
                completed=True
            ).select_related('course', 'lesson').order_by('-updated_at')[:5]
            
            return Response({
                'stats': stats,
                'in_progress_courses': CourseListSerializer(
                    [progress.course for progress in in_progress_courses], 
                    many=True,
                    context={'request': request}
                ).data,
                'recommended_courses': CourseListSerializer(
                    recommended_courses, 
                    many=True,
                    context={'request': request}
                ).data,
                'recent_badges': UserBadgeSerializer(recent_badges, many=True).data,
                'recent_activity': UserProgressSerializer(recent_activity, many=True).data
            })
        
        except Exception as e:
            logger.error(f"Erreur lors de la récupération du dashboard: {str(e)}")
            return Response(
                {'error': 'Erreur lors de la récupération des données du dashboard'}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def _calculate_streak(self, user):
        """
        Calculer la série de jours consécutifs (simplifié)
        """
        try:
            # Logique simplifiée pour le hackathon
            today = timezone.now().date()
            streak = 0
            
            for i in range(7):
                check_date = today - timedelta(days=i)
                if UserProgress.objects.filter(
                    user=user, 
                    updated_at__date=check_date
                ).exists():
                    streak += 1
                else:
                    break
            
            return streak
        except:
            return 0

class ProfileViewSet(viewsets.ViewSet):
    """
    ViewSet pour la gestion du profil
    """
    permission_classes = [IsAuthenticated]

    def retrieve(self, request):
        """
        Récupérer le profil de l'utilisateur connecté
        """
        try:
            user = request.user
            serializer = UserSerializer(user)
            return Response(serializer.data)
        
        except Exception as e:
            logger.error(f"Erreur lors de la récupération du profil: {str(e)}")
            return Response(
                {'error': 'Erreur lors de la récupération du profil'}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def update(self, request):
        """
        Mettre à jour le profil de l'utilisateur connecté
        """
        try:
            user = request.user
            
            # Mettre à jour l'utilisateur
            user_serializer = UserSerializer(user, data=request.data, partial=True)
            if user_serializer.is_valid():
                user_serializer.save()
            
            # Mettre à jour le profil
            profile_serializer = UserProfileSerializer(
                user.profile, 
                data=request.data, 
                partial=True
            )
            
            if profile_serializer.is_valid():
                profile_serializer.save()
                
                logger.info(f"Profil mis à jour pour: {user.username}")
                
                return Response({
                    'user': user_serializer.data,
                    'profile': profile_serializer.data,
                    'message': 'Profil mis à jour avec succès'
                }, status=status.HTTP_200_OK)
            
            return Response(profile_serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        except Exception as e:
            logger.error(f"Erreur lors de la mise à jour du profil: {str(e)}")
            return Response(
                {'error': 'Erreur lors de la mise à jour du profil'}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['get'])
    def progress(self, request):
        """
        Récupérer la progression détaillée de l'utilisateur
        """
        try:
            user = request.user
            
            # Progression par cours
            course_progress = []
            user_courses = UserProgress.objects.filter(
                user=user
            ).values('course').distinct()
            
            for progress in user_courses:
                course = Course.objects.get(id=progress['course'])
                completed_lessons = UserProgress.objects.filter(
                    user=user, 
                    course=course, 
                    completed=True
                ).count()
                total_lessons = course.total_lessons
                progress_percentage = int((completed_lessons / total_lessons) * 100) if total_lessons > 0 else 0
                
                course_progress.append({
                    'course': CourseListSerializer(course, context={'request': request}).data,
                    'completed_lessons': completed_lessons,
                    'total_lessons': total_lessons,
                    'progress_percentage': progress_percentage
                })
            
            # Historique des quiz
            quiz_history = UserQuizAttempt.objects.filter(
                user=user
            ).select_related('quiz', 'quiz__lesson', 'quiz__lesson__course').order_by('-attempted_at')[:10]
            
            # Badges
            badges = UserBadge.objects.filter(user=user).select_related('badge', 'course')
            
            return Response({
                'course_progress': course_progress,
                'quiz_history': UserQuizAttemptSerializer(quiz_history, many=True).data,
                'badges': UserBadgeSerializer(badges, many=True).data
            })
        
        except Exception as e:
            logger.error(f"Erreur lors de la récupération de la progression: {str(e)}")
            return Response(
                {'error': 'Erreur lors de la récupération de la progression'}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['post'])
    def update_preferences(self, request):
        """
        Mettre à jour les préférences utilisateur
        """
        try:
            user = request.user
            serializer = UserPreferencesSerializer(
                user.profile, 
                data=request.data, 
                partial=True
            )
            
            if serializer.is_valid():
                serializer.save()
                
                logger.info(f"Préférences mises à jour pour: {user.username}")
                
                return Response({
                    'message': 'Préférences mises à jour avec succès',
                    'preferences': serializer.data
                }, status=status.HTTP_200_OK)
            
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        except Exception as e:
            logger.error(f"Erreur lors de la mise à jour des préférences: {str(e)}")
            return Response(
                {'error': 'Erreur lors de la mise à jour des préférences'}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

# ============================================================================
# VUES SUPPLEMENTAIRES
# ============================================================================

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def user_recommendations(request):
    """
    Récupérer les recommandations personnalisées pour l'utilisateur
    """
    try:
        user = request.user
        preferred_language = user.profile.preferred_language
        
        # Cours dans la langue préférée non commencés
        enrolled_course_ids = UserProgress.objects.filter(user=user).values_list('course_id', flat=True)
        
        recommended_courses = Course.objects.filter(
            is_active=True,
            language=preferred_language
        ).exclude(
            id__in=enrolled_course_ids
        ).order_by('?')[:6]
        
        serializer = CourseListSerializer(
            recommended_courses, 
            many=True, 
            context={'request': request}
        )
        
        return Response(serializer.data)
    
    except Exception as e:
        logger.error(f"Erreur lors de la récupération des recommandations: {str(e)}")
        return Response(
            {'error': 'Erreur lors de la récupération des recommandations'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def leaderboard(request):
    """
    Classement des utilisateurs par XP
    """
    try:
        # Récupérer les utilisateurs avec leur XP total
        users_with_xp = User.objects.annotate(
            total_xp=Sum('userprogress__score')
        ).filter(
            total_xp__gt=0
        ).order_by('-total_xp')[:10]
        
        leaderboard_data = []
        for rank, user in enumerate(users_with_xp, 1):
            leaderboard_data.append({
                'rank': rank,
                'username': user.username,
                'full_name': f"{user.first_name} {user.last_name}".strip() or user.username,
                'xp': user.total_xp or 0,
                'level': user.profile.current_level,
                'avatar': user.profile.avatar,
                'completed_courses': user.profile.completed_courses_count
            })
        
        return Response(leaderboard_data)
    
    except Exception as e:
        logger.error(f"Erreur lors de la récupération du classement: {str(e)}")
        return Response(
            {'error': 'Erreur lors de la récupération du classement'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

@api_view(['GET'])
@permission_classes([AllowAny])
def health_check(request):
    """
    Endpoint de santé de l'API
    """
    return Response({
        'status': 'healthy',
        'timestamp': timezone.now(),
        'version': '1.0.0'
    })

# ============================================================================
# VUES ADMIN (Développement seulement)
# ============================================================================

@api_view(['GET'])
@permission_classes([IsAdminUser])
def admin_stats(request):
    """
    Statistiques globales de la plateforme (admin seulement)
    """
    try:
        stats = {
            'total_users': User.objects.count(),
            'total_courses': Course.objects.count(),
            'total_lessons': Lesson.objects.count(),
            'active_courses': Course.objects.filter(is_active=True).count(),
            'total_enrollments': UserProgress.objects.count(),
            'completed_courses': UserProgress.objects.filter(completed=True).values('course').distinct().count(),
            'total_quiz_attempts': UserQuizAttempt.objects.count(),
            'average_quiz_score': UserQuizAttempt.objects.filter(is_correct=True).count() / UserQuizAttempt.objects.count() * 100 if UserQuizAttempt.objects.count() > 0 else 0,
        }
        
        return Response(stats)
    
    except Exception as e:
        logger.error(f"Erreur lors de la récupération des stats admin: {str(e)}")
        return Response(
            {'error': 'Erreur lors de la récupération des statistiques'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )