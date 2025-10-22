from django.db import models
from django.contrib.auth.models import User
from django.utils.translation import gettext_lazy as _

class Language(models.Model):
    name = models.CharField(max_length=100, verbose_name=_("Langue locale"))
    code = models.CharField(max_length=10, unique=True, verbose_name=_("Code de la langue"))
    flag_emoji = models.CharField(max_length=10, default="🇬🇳", verbose_name=_("Emoji drapeau"))

    class Meta:
        verbose_name = _("Langue")
        verbose_name_plural = _("Langues")

    def __str__(self):
        return self.name

class Category(models.Model):
    name = models.CharField(max_length=100, verbose_name=_("Nom de la catégorie"))
    description = models.TextField(blank=True, verbose_name=_("Description"))
    icon = models.CharField(max_length=50, default="fas fa-folder", verbose_name=_("Icône"))
    color = models.CharField(max_length=20, default="blue", verbose_name=_("Couleur"))

    class Meta:
        verbose_name = _("Catégorie")
        verbose_name_plural = _("Catégories")

    def __str__(self):
        return self.name

class Course(models.Model):
    DIFFICULTY_LEVELS = [
        ('debutant', 'Débutant'),
        ('intermediaire', 'Intermédiaire'),
        ('avance', 'Avancé'),
    ]

    title = models.CharField(max_length=200, verbose_name=_("Titre du cours"))
    description = models.TextField(verbose_name=_("Description"))
    category = models.ForeignKey(Category, on_delete=models.CASCADE, verbose_name=_("Catégorie"))
    language = models.ForeignKey(Language, on_delete=models.CASCADE, verbose_name=_("Langue"))
    thumbnail = models.URLField(verbose_name=_("Image de couverture"), blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    difficulty = models.CharField(
        max_length=20,
        choices=DIFFICULTY_LEVELS,
        default='debutant',
        verbose_name=_("Niveau de difficulté")
    )
    estimated_duration = models.IntegerField(default=30, help_text="Durée estimée en minutes", verbose_name=_("Durée estimée"))
    is_active = models.BooleanField(default=True, verbose_name=_("Actif"))
    order = models.PositiveIntegerField(default=0, verbose_name=_("Ordre d'affichage"))

    class Meta:
        verbose_name = _("Cours")
        verbose_name_plural = _("Cours")
        ordering = ['order', 'created_at']

    def __str__(self):
        return self.title

    @property
    def total_lessons(self):
        return self.lessons.count()

    @property
    def total_duration(self):
        return sum(lesson.duration_minutes or 0 for lesson in self.lessons.all())

class Lesson(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="lessons")
    title = models.CharField(max_length=200, verbose_name=_("Titre de la leçon"))
    content = models.TextField(verbose_name=_("Contenu éducatif"))
    audio_url = models.URLField(verbose_name=_("Lien audio"), blank=True, null=True)
    video_url = models.URLField(verbose_name=_("Lien de la vidéo"), blank=True, null=True)
    duration_minutes = models.IntegerField(default=5, verbose_name=_("Durée en minutes"))
    order = models.PositiveIntegerField(default=0, verbose_name=_("Ordre"))
    is_active = models.BooleanField(default=True, verbose_name=_("Actif"))
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("Leçon")
        verbose_name_plural = _("Leçons")
        ordering = ['order']

    def __str__(self):
        return f"{self.course.title} - {self.title}"

# Modifie ton modèle Quiz pour permettre plusieurs quiz par leçon
class Quiz(models.Model):
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="quizzes")  # Changé de OneToOne à ForeignKey
    title = models.CharField(max_length=200, verbose_name=_("Titre du quiz"), default="Quiz")
    question = models.TextField(verbose_name=_("Question"))
    option_a = models.CharField(max_length=255, verbose_name=_("Option A"))
    option_b = models.CharField(max_length=255, verbose_name=_("Option B"))
    option_c = models.CharField(max_length=255, verbose_name=_("Option C"))
    correct_answer = models.CharField(
        max_length=1, 
        choices=[('A', 'A'), ('B', 'B'), ('C', 'C')],
        verbose_name=_("Bonne réponse")
    )
    explanation = models.TextField(blank=True, null=True, verbose_name=_("Explication"))
    points = models.IntegerField(default=10, verbose_name=_("Points"))
    order = models.PositiveIntegerField(default=0, verbose_name=_("Ordre"))
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("Quiz")
        verbose_name_plural = _("Quiz")
        ordering = ['order', 'created_at']  # S'assurer de l'ordre
        
    def __str__(self):
        return f"Quiz: {self.lesson.title} - {self.title}"
class UserProgress(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    course = models.ForeignKey(Course, on_delete=models.CASCADE)
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, null=True, blank=True)
    completed = models.BooleanField(default=False)
    score = models.IntegerField(default=0)
    time_spent = models.IntegerField(default=0, help_text="Temps passé en secondes")
    updated_at = models.DateTimeField(auto_now=True)
    started_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("Progression utilisateur")
        verbose_name_plural = _("Progressions utilisateurs")
        unique_together = ('user', 'lesson')

    def __str__(self):
        return f"{self.user.username} - {self.lesson.title if self.lesson else self.course.title}"

class UserQuizAttempt(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE)
    selected_answer = models.CharField(max_length=1, choices=[('A', 'A'), ('B', 'B'), ('C', 'C')])
    is_correct = models.BooleanField(default=False)
    attempted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("Tentative de quiz")
        verbose_name_plural = _("Tentatives de quiz")

    def __str__(self):
        return f"{self.user.username} - {self.quiz.lesson.title}"

class Badge(models.Model):
    name = models.CharField(max_length=100, verbose_name=_("Nom du badge"))
    description = models.TextField(verbose_name=_("Description"))
    icon = models.CharField(max_length=50, default="fas fa-award", verbose_name=_("Icône"))
    color = models.CharField(max_length=20, default="gold", verbose_name=_("Couleur"))
    criteria_type = models.CharField(
        max_length=50,
        choices=[
            ('course_completed', 'Cours terminé'),
            ('quiz_perfect', 'Quiz parfait'),
            ('streak', 'Série'),
            ('language_master', 'Maîtrise de langue'),
        ],
        verbose_name=_("Type de critère")
    )
    criteria_value = models.IntegerField(default=1, verbose_name=_("Valeur du critère"))

    class Meta:
        verbose_name = _("Badge")
        verbose_name_plural = _("Badges")

    def __str__(self):
        return self.name

class UserBadge(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    badge = models.ForeignKey(Badge, on_delete=models.CASCADE)
    awarded_at = models.DateTimeField(auto_now_add=True)
    course = models.ForeignKey(Course, on_delete=models.CASCADE, null=True, blank=True)

    class Meta:
        verbose_name = _("Badge utilisateur")
        verbose_name_plural = _("Badges utilisateurs")
        unique_together = ('user', 'badge', 'course')

    def __str__(self):
        return f"{self.user.username} - {self.badge.name}"

class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    preferred_language = models.ForeignKey(Language, on_delete=models.SET_NULL, null=True, blank=True)
    phone = models.CharField(max_length=20, blank=True, verbose_name=_("Téléphone"))
    bio = models.TextField(blank=True, verbose_name=_("Bio"))
    avatar = models.URLField(blank=True, null=True, verbose_name=_("Avatar"))
    email_notifications = models.BooleanField(default=True, verbose_name=_("Notifications email"))
    auto_audio = models.BooleanField(default=True, verbose_name=_("Audio automatique"))
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("Profil utilisateur")
        verbose_name_plural = _("Profils utilisateurs")

    def __str__(self):
        return f"Profil de {self.user.username}"

    @property
    def completed_courses_count(self):
        return UserProgress.objects.filter(
            user=self.user, 
            completed=True
        ).values('course').distinct().count()

    @property
    def total_xp(self):
        return UserProgress.objects.filter(user=self.user).aggregate(
            total_xp=models.Sum('score')
        )['total_xp'] or 0

    @property
    def current_level(self):
        xp = self.total_xp
        if xp < 100:
            return 1
        elif xp < 300:
            return 2
        elif xp < 600:
            return 3
        elif xp < 1000:
            return 4
        else:
            return 5