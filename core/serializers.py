from rest_framework import serializers
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from .models import (
    Language, Category, Course, Lesson, Quiz, 
    UserProgress, UserQuizAttempt, Badge, UserBadge, UserProfile
)

# ============================================================================
# SERIALIZERS DE BASE
# ============================================================================

class LanguageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Language
        fields = ['id', 'name', 'code', 'flag_emoji']

class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ['id', 'name', 'description', 'icon', 'color']

class UserProfileSerializer(serializers.ModelSerializer):
    preferred_language = LanguageSerializer(read_only=True)
    preferred_language_id = serializers.PrimaryKeyRelatedField(
        queryset=Language.objects.all(), 
        source='preferred_language',
        write_only=True,
        required=False
    )
    
    completed_courses_count = serializers.ReadOnlyField()
    total_xp = serializers.ReadOnlyField()
    current_level = serializers.ReadOnlyField()

    class Meta:
        model = UserProfile
        fields = [
            'id', 'preferred_language', 'preferred_language_id', 'phone', 'bio', 
            'avatar', 'email_notifications', 'auto_audio', 'completed_courses_count',
            'total_xp', 'current_level', 'created_at', 'updated_at'
        ]

class UserSerializer(serializers.ModelSerializer):
    profile = UserProfileSerializer(read_only=True)
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name', 'full_name', 'profile']

    def get_full_name(self, obj):
        return f"{obj.first_name} {obj.last_name}".strip() or obj.username

# ============================================================================
# SERIALIZERS D'AUTHENTIFICATION
# ============================================================================

class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=True, validators=[validate_password])
    password2 = serializers.CharField(write_only=True, required=True)
    preferred_language = serializers.CharField(write_only=True, required=False, default='fr')
    phone = serializers.CharField(write_only=True, required=False, allow_blank=True)

    class Meta:
        model = User
        fields = ['username', 'email', 'password', 'password2', 'first_name', 'last_name', 'preferred_language', 'phone']

    def validate(self, attrs):
        if attrs['password'] != attrs['password2']:
            raise serializers.ValidationError({"password": "Les mots de passe ne correspondent pas."})
        
        if User.objects.filter(username=attrs['username']).exists():
            raise serializers.ValidationError({"username": "Ce nom d'utilisateur est déjà utilisé."})
        
        if User.objects.filter(email=attrs['email']).exists():
            raise serializers.ValidationError({"email": "Cet email est déjà utilisé."})
        
        return attrs

    def create(self, validated_data):
        # Extraire les champs supplémentaires
        preferred_language_code = validated_data.pop('preferred_language', 'fr')
        phone = validated_data.pop('phone', '')
        
        # Créer l'utilisateur
        user = User.objects.create(
            username=validated_data['username'],
            email=validated_data['email'],
            first_name=validated_data.get('first_name', ''),
            last_name=validated_data.get('last_name', '')
        )
        
        user.set_password(validated_data['password'])
        user.save()

        # Créer le profil utilisateur
        try:
            language = Language.objects.get(code=preferred_language_code)
        except Language.DoesNotExist:
            language = Language.objects.first()

        UserProfile.objects.create(
            user=user,
            preferred_language=language,
            phone=phone
        )

        return user

class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(required=True)
    password = serializers.CharField(required=True, write_only=True)

    def validate(self, attrs):
        username = attrs.get('username')
        password = attrs.get('password')

        if not username or not password:
            raise serializers.ValidationError("Le nom d'utilisateur et le mot de passe sont requis.")

        return attrs

# ============================================================================
# SERIALIZERS PÉDAGOGIQUES
# ============================================================================

class QuizSerializer(serializers.ModelSerializer):
    class Meta:
        model = Quiz
        fields = ['id', 'title', 'question', 'option_a', 'option_b', 'option_c', 'explanation', 'points']
        read_only_fields = ['correct_answer']  # Ne pas exposer la bonne réponse

# Dans serializers.py - UN SEUL LessonSerializer CORRECT

class LessonSerializer(serializers.ModelSerializer):
    quizzes = QuizSerializer(many=True, read_only=True)  # CORRIGÉ: quizzes au pluriel
    is_completed = serializers.SerializerMethodField()
    course_title = serializers.CharField(source='course.title', read_only=True)

    class Meta:
        model = Lesson
        fields = [
            'id', 'title', 'content', 'audio_url', 'video_url', 
            'duration_minutes', 'order', 'quizzes', 'is_completed', 'course_title'  # CORRIGÉ: quizzes
        ]

    def get_is_completed(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return UserProgress.objects.filter(
                user=request.user, 
                lesson=obj, 
                completed=True
            ).exists()
        return False

# SUPPRIMEZ l'ancien LessonSerializer avec 'quiz' au singulier

class CourseListSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    language = LanguageSerializer(read_only=True)
    total_lessons = serializers.ReadOnlyField()
    total_duration = serializers.ReadOnlyField()
    progress = serializers.SerializerMethodField()
    is_enrolled = serializers.SerializerMethodField()

    class Meta:
        model = Course
        fields = [
            'id', 'title', 'description', 'category', 'language', 'thumbnail',
            'difficulty', 'estimated_duration', 'total_lessons', 'total_duration',
            'progress', 'is_enrolled', 'created_at'
        ]

    def get_progress(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            progress = UserProgress.objects.filter(
                user=request.user, 
                course=obj, 
                completed=True
            ).count()
            total_lessons = obj.total_lessons
            return int((progress / total_lessons) * 100) if total_lessons > 0 else 0
        return 0

    def get_is_enrolled(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return UserProgress.objects.filter(
                user=request.user, 
                course=obj
            ).exists()
        return False

class CourseDetailSerializer(CourseListSerializer):
    lessons = LessonSerializer(many=True, read_only=True)

    class Meta(CourseListSerializer.Meta):
        fields = CourseListSerializer.Meta.fields + ['lessons']

# ============================================================================
# SERIALIZERS DE PROGRESSION
# ============================================================================

class UserProgressSerializer(serializers.ModelSerializer):
    course_title = serializers.CharField(source='course.title', read_only=True)
    lesson_title = serializers.CharField(source='lesson.title', read_only=True)
    course_thumbnail = serializers.CharField(source='course.thumbnail', read_only=True)

    class Meta:
        model = UserProgress
        fields = [
            'id', 'course', 'course_title', 'lesson', 'lesson_title', 
            'course_thumbnail', 'completed', 'score', 'time_spent', 
            'updated_at', 'started_at'
        ]

class UserQuizAttemptSerializer(serializers.ModelSerializer):
    quiz_title = serializers.CharField(source='quiz.lesson.title', read_only=True)
    correct_answer = serializers.CharField(source='quiz.correct_answer', read_only=True)
    course_title = serializers.CharField(source='quiz.lesson.course.title', read_only=True)

    class Meta:
        model = UserQuizAttempt
        fields = [
            'id', 'quiz', 'quiz_title', 'course_title', 'selected_answer', 
            'correct_answer', 'is_correct', 'attempted_at'
        ]

class BadgeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Badge
        fields = ['id', 'name', 'description', 'icon', 'color', 'criteria_type', 'criteria_value']

class UserBadgeSerializer(serializers.ModelSerializer):
    badge = BadgeSerializer(read_only=True)
    course_title = serializers.CharField(source='course.title', read_only=True, allow_null=True)

    class Meta:
        model = UserBadge
        fields = ['id', 'badge', 'course', 'course_title', 'awarded_at']


# ============================================================================
# SERIALIZERS POUR LES INTERACTIONS
# ============================================================================

class QuizSubmissionSerializer(serializers.Serializer):
    quiz_id = serializers.IntegerField(required=True)
    selected_answer = serializers.ChoiceField(
        choices=[('A', 'A'), ('B', 'B'), ('C', 'C')],
        required=True
    )

    def validate(self, attrs):
        quiz_id = attrs.get('quiz_id')
        try:
            quiz = Quiz.objects.get(id=quiz_id)
        except Quiz.DoesNotExist:
            raise serializers.ValidationError({"quiz_id": "Quiz introuvable."})
        
        attrs['quiz'] = quiz
        return attrs

    def create(self, validated_data):
        request = self.context.get('request')
        quiz = validated_data['quiz']
        selected_answer = validated_data['selected_answer']
        
        # Vérifier si la réponse est correcte
        is_correct = (selected_answer == quiz.correct_answer)
        
        # Créer ou mettre à jour la tentative
        attempt, created = UserQuizAttempt.objects.update_or_create(
            user=request.user,
            quiz=quiz,
            defaults={
                'selected_answer': selected_answer,
                'is_correct': is_correct
            }
        )
        
        # Mettre à jour la progression
        lesson = quiz.lesson
        course = lesson.course
        
        # Marquer la leçon comme complétée si le quiz est réussi
        if is_correct:
            progress, created = UserProgress.objects.get_or_create(
                user=request.user,
                course=course,
                lesson=lesson,
                defaults={
                    'completed': True,
                    'score': quiz.points
                }
            )
            if not created:
                progress.completed = True
                progress.score = quiz.points
                progress.save()
        
        return attempt


# Dans serializers.py - MODIFIER le LessonSerializer
class LessonSerializer(serializers.ModelSerializer):
    quizzes = QuizSerializer(many=True, read_only=True)  # CHANGÉ: quiz -> quizzes, many=True
    is_completed = serializers.SerializerMethodField()
    course_title = serializers.CharField(source='course.title', read_only=True)

    class Meta:
        model = Lesson
        fields = [
            'id', 'title', 'content', 'audio_url', 'video_url', 
            'duration_minutes', 'order', 'quizzes', 'is_completed', 'course_title'  # CHANGÉ: quiz -> quizzes
        ]

    def get_is_completed(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return UserProgress.objects.filter(
                user=request.user, 
                lesson=obj, 
                completed=True
            ).exists()
        return False
    
# ============================================================================
# SERIALIZERS POUR LE DASHBOARD
# ============================================================================

class DashboardStatsSerializer(serializers.Serializer):
    total_courses = serializers.IntegerField()
    completed_courses = serializers.IntegerField()
    total_lessons = serializers.IntegerField()
    completed_lessons = serializers.IntegerField()
    total_xp = serializers.IntegerField()
    current_level = serializers.IntegerField()
    weekly_progress = serializers.IntegerField()
    streak_days = serializers.IntegerField()

class ContinueLearningSerializer(serializers.ModelSerializer):
    course = CourseListSerializer(read_only=True)
    last_lesson = LessonSerializer(read_only=True)
    progress_percentage = serializers.SerializerMethodField()

    class Meta:
        model = UserProgress
        fields = ['course', 'last_lesson', 'progress_percentage', 'updated_at']

    def get_progress_percentage(self, obj):
        total_lessons = obj.course.total_lessons
        completed_lessons = UserProgress.objects.filter(
            user=obj.user, 
            course=obj.course, 
            completed=True
        ).count()
        return int((completed_lessons / total_lessons) * 100) if total_lessons > 0 else 0

# ============================================================================
# SERIALIZERS POUR LES INTERACTIONS
# ============================================================================

class QuizSubmissionSerializer(serializers.Serializer):
    quiz_id = serializers.IntegerField(required=True)
    selected_answer = serializers.ChoiceField(
        choices=[('A', 'A'), ('B', 'B'), ('C', 'C')],
        required=True
    )

    def validate(self, attrs):
        quiz_id = attrs.get('quiz_id')
        try:
            quiz = Quiz.objects.get(id=quiz_id)
        except Quiz.DoesNotExist:
            raise serializers.ValidationError({"quiz_id": "Quiz introuvable."})
        
        attrs['quiz'] = quiz
        return attrs

    def create(self, validated_data):
        request = self.context.get('request')
        quiz = validated_data['quiz']
        selected_answer = validated_data['selected_answer']
        
        # Vérifier si la réponse est correcte
        is_correct = (selected_answer == quiz.correct_answer)
        
        # Créer ou mettre à jour la tentative
        attempt, created = UserQuizAttempt.objects.update_or_create(
            user=request.user,
            quiz=quiz,
            defaults={
                'selected_answer': selected_answer,
                'is_correct': is_correct
            }
        )
        
        # Mettre à jour la progression
        lesson = quiz.lesson
        course = lesson.course
        
        # Marquer la leçon comme complétée si le quiz est réussi
        if is_correct:
            progress, created = UserProgress.objects.get_or_create(
                user=request.user,
                course=course,
                lesson=lesson,
                defaults={
                    'completed': True,
                    'score': quiz.points
                }
            )
            if not created:
                progress.completed = True
                progress.score = quiz.points
                progress.save()
        
        return attempt

class LessonProgressSerializer(serializers.Serializer):
    lesson_id = serializers.IntegerField(required=True)
    time_spent = serializers.IntegerField(default=0, min_value=0)
    completed = serializers.BooleanField(default=False)

    def validate(self, attrs):
        lesson_id = attrs.get('lesson_id')
        try:
            lesson = Lesson.objects.get(id=lesson_id)
        except Lesson.DoesNotExist:
            raise serializers.ValidationError({"lesson_id": "Leçon introuvable."})
        
        attrs['lesson'] = lesson
        return attrs

    def create(self, validated_data):
        request = self.context.get('request')
        lesson = validated_data['lesson']
        time_spent = validated_data.get('time_spent', 0)
        completed = validated_data.get('completed', False)
        
        course = lesson.course
        
        # Mettre à jour ou créer la progression
        progress, created = UserProgress.objects.update_or_create(
            user=request.user,
            course=course,
            lesson=lesson,
            defaults={
                'time_spent': time_spent,
                'completed': completed
            }
        )
        
        return progress

# ============================================================================
# SERIALIZERS POUR LES PREFERENCES
# ============================================================================

class UserPreferencesSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserProfile
        fields = [
            'email_notifications', 
            'auto_audio', 
            'preferred_language'
        ]

    def update(self, instance, validated_data):
        # Mettre à jour les préférences
        instance.email_notifications = validated_data.get('email_notifications', instance.email_notifications)
        instance.auto_audio = validated_data.get('auto_audio', instance.auto_audio)
        
        preferred_language = validated_data.get('preferred_language')
        if preferred_language:
            instance.preferred_language = preferred_language
            
        instance.save()
        return instance