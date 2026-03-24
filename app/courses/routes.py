from flask import render_template, request, flash, redirect, url_for, session
from datetime import datetime, timedelta
from app.courses import courses_bp
from app.courses.service import (
    add_course, list_courses, delete_course, get_course_by_id,
    update_course, search_courses, cancel_course, get_courses_for_week,
    add_course_rating, get_course_feedback, get_average_rating
)
from app.teachers.service import list_teachers
from app.classes.service import list_classes
from app.rooms.service import list_rooms
from app.auth.decorators import login_required, role_required
from app.students.service import get_student_by_email

def get_teacher_by_email(email):
    from app.teachers.service import _load_teachers
    teachers = _load_teachers()
    for t in teachers:
        if t['email'] == email:
            return t
    return None

@courses_bp.route('/')
@login_required
def list():
    role = session.get('user_role')
    q = request.args.get('q', '')
    page = request.args.get('page', 1, type=int)
    per_page = 5

    all_courses = list_courses()
    if q:
        all_courses = search_courses(q)

    # Filtrer selon le rôle
    if role == 'admin':
        filtered_courses = all_courses
    elif role == 'teacher':
        teacher = get_teacher_by_email(session['user_email'])
        if teacher:
            filtered_courses = [c for c in all_courses if c['teacher_id'] == teacher['id']]
        else:
            flash('Enseignant non trouvé.', 'danger')
            return redirect(url_for('dashboard.index'))
    else:  # student
        student = get_student_by_email(session['user_email'])
        if student and student.get('class_id'):
            filtered_courses = [c for c in all_courses if c['class_id'] == student['class_id']]
        else:
            filtered_courses = []
            flash('Aucune classe affectée.', 'info')

    # Pagination
    total = len(filtered_courses)
    total_pages = (total + per_page - 1) // per_page
    start = (page - 1) * per_page
    end = start + per_page
    paginated_courses = filtered_courses[start:end]

    # Choisir le template
    if role == 'admin':
        template = 'courses/list.html'
    elif role == 'teacher':
        template = 'courses/teacher_courses.html'
    else:
        template = 'courses/student_courses.html'

    print(f"DEBUG: Rendering {template} with page={page}, total_pages={total_pages}, courses_count={len(paginated_courses)}")
    return render_template(template, courses=paginated_courses, query=q,
                           page=page, total_pages=total_pages)

@courses_bp.route('/create', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def create():
    teachers = list_teachers()
    classes = list_classes()
    rooms = list_rooms()
    if request.method == 'POST':
        title = request.form.get('title')
        teacher_id = request.form.get('teacher_id')
        class_id = request.form.get('class_id')
        date_str = request.form.get('date')
        time_str = request.form.get('time')
        duration = request.form.get('duration')
        mode = request.form.get('mode')
        room_id = request.form.get('room_id') if mode == 'Présentiel' else None

        if not all([title, teacher_id, class_id, date_str, time_str, duration, mode]):
            flash('Tous les champs obligatoires doivent être remplis.', 'danger')
            return redirect(url_for('courses.create'))

        try:
            start_datetime = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
            duration = int(duration)
            teacher_id = int(teacher_id)
            class_id = int(class_id)
            if room_id:
                room_id = int(room_id)
        except ValueError:
            flash('Données invalides (date, heure, durée).', 'danger')
            return redirect(url_for('courses.create'))

        try:
            add_course(title, teacher_id, class_id, start_datetime, duration, mode, room_id)
            flash('Cours créé.', 'success')
            return redirect(url_for('courses.list'))
        except ValueError as e:
            flash(str(e), 'danger')
            return redirect(url_for('courses.create'))

    return render_template('courses/create.html', teachers=teachers, classes=classes, rooms=rooms)

@courses_bp.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def edit(id):
    course = get_course_by_id(id)
    if not course:
        flash('Cours introuvable.', 'danger')
        return redirect(url_for('courses.list'))
    teachers = list_teachers()
    classes = list_classes()
    rooms = list_rooms()

    if request.method == 'POST':
        title = request.form.get('title')
        teacher_id = request.form.get('teacher_id')
        class_id = request.form.get('class_id')
        date_str = request.form.get('date')
        time_str = request.form.get('time')
        duration = request.form.get('duration')
        mode = request.form.get('mode')
        room_id = request.form.get('room_id') if mode == 'Présentiel' else None

        if not all([title, teacher_id, class_id, date_str, time_str, duration, mode]):
            flash('Tous les champs obligatoires doivent être remplis.', 'danger')
            return redirect(url_for('courses.edit', id=id))

        try:
            start_datetime = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
            duration = int(duration)
            teacher_id = int(teacher_id)
            class_id = int(class_id)
            if room_id:
                room_id = int(room_id)
        except ValueError:
            flash('Données invalides (date, heure, durée).', 'danger')
            return redirect(url_for('courses.edit', id=id))

        try:
            update_course(id, title=title, teacher_id=teacher_id, class_id=class_id,
                          start_datetime=start_datetime, duration=duration, mode=mode, room_id=room_id)
            flash('Cours modifié.', 'success')
            return redirect(url_for('courses.list'))
        except ValueError as e:
            flash(str(e), 'danger')
            return redirect(url_for('courses.edit', id=id))

    start_dt = datetime.fromisoformat(course['start_datetime'])
    course_date = start_dt.strftime("%Y-%m-%d")
    course_time = start_dt.strftime("%H:%M")
    return render_template('courses/edit.html', course=course, teachers=teachers,
                           classes=classes, rooms=rooms,
                           course_date=course_date, course_time=course_time)

@courses_bp.route('/delete/<int:id>')
@login_required
@role_required('admin')
def delete(id):
    delete_course(id)
    flash('Cours supprimé.', 'info')
    return redirect(url_for('courses.list'))

@courses_bp.route('/cancel/<int:id>')
@login_required
def cancel(id):
    role = session.get('user_role')
    course = get_course_by_id(id)
    if not course:
        flash('Cours introuvable.', 'danger')
        return redirect(url_for('courses.list'))
    if role == 'admin':
        cancel_course(id)
        flash('Cours annulé.', 'warning')
    elif role == 'teacher':
        teacher = get_teacher_by_email(session['user_email'])
        if teacher and course['teacher_id'] == teacher['id']:
            cancel_course(id)
            flash('Cours annulé.', 'warning')
        else:
            flash('Vous ne pouvez pas annuler ce cours.', 'danger')
    else:
        flash('Vous n\'avez pas le droit d\'annuler un cours.', 'danger')
    return redirect(url_for('courses.list'))


@courses_bp.route('/<int:id>/feedback', methods=['GET', 'POST'])
@login_required
def view_feedback(id):
    course = get_course_by_id(id)
    if not course:
        flash('Cours introuvable.', 'danger')
        return redirect(url_for('courses.list'))

    role = session.get('user_role')
    student_data = None
    if role == 'student':
        student_data = get_student_by_email(session.get('user_email'))

    if request.method == 'POST':
        if role != 'student' or not student_data:
            flash('Vous n\'avez pas la permission de noter.', 'danger')
            return redirect(url_for('courses.view_feedback', id=id))

        rating = request.form.get('rating', type=int)
        comment = request.form.get('comment', '').strip()

        if not rating or rating < 1 or rating > 5:
            flash('Veuillez choisir une note entre 1 et 5.', 'danger')
            return redirect(url_for('courses.view_feedback', id=id))

        if add_course_rating(id, student_data['id'], rating, comment):
            flash('Merci pour votre avis, il a été pris en compte.', 'success')
            return redirect(url_for('courses.view_feedback', id=id))

        flash('Impossible d\'enregistrer votre avis.', 'danger')
        return redirect(url_for('courses.view_feedback', id=id))

    feedback = get_course_feedback(id)
    avg_rating = get_average_rating(id)
    return render_template('courses/feedback.html', course=course, feedback=feedback, avg_rating=avg_rating, student=student_data)


@courses_bp.route('/schedule/week')
@login_required
def week_schedule():
    role = session.get('user_role')
    date_param = request.args.get('date')
    if date_param:
        try:
            base_date = datetime.strptime(date_param, "%Y-%m-%d")
        except ValueError:
            base_date = datetime.now()
    else:
        base_date = datetime.now()
    start_of_week = base_date - timedelta(days=base_date.weekday())
    start_of_week = start_of_week.replace(hour=0, minute=0, second=0, microsecond=0)

    # Récupérer tous les cours de la semaine
    all_courses = get_courses_for_week(start_of_week)

    # Filtrer selon le rôle
    page_title = 'Planning du'
    if role == 'admin':
        courses = all_courses
        page_title = 'Planning du'
    elif role == 'teacher':
        teacher = get_teacher_by_email(session['user_email'])
        if teacher:
            courses = [c for c in all_courses if c['teacher_id'] == teacher['id']]
            page_title = 'Mon emploi du temps'
        else:
            flash('Enseignant non trouvé.', 'danger')
            return redirect(url_for('dashboard.index'))
    else:  # student
        student = get_student_by_email(session['user_email'])
        if student and student.get('class_id'):
            courses = [c for c in all_courses if c['class_id'] == student['class_id']]
            page_title = 'Mon emploi du temps'
        else:
            courses = []
            page_title = 'Mon emploi du temps'
            flash('Aucune classe affectée.', 'info')

    # Organiser par jour
    week_days = []
    for i in range(7):
        day_date = start_of_week + timedelta(days=i)
        day_courses = [c for c in courses if c['start_datetime'].date() == day_date.date()]
        week_days.append({
            'date': day_date,
            'courses': day_courses
        })

    return render_template('courses/week_schedule.html', week_days=week_days,
                           start_of_week=start_of_week,
                           prev_week=start_of_week - timedelta(days=7),
                           next_week=start_of_week + timedelta(days=7),
                           page_title=page_title,
                           timedelta=timedelta)

@courses_bp.route('/schedule')
@login_required
def schedule():
    return redirect(url_for('courses.week_schedule'))
@courses_bp.route('/my_schedule')
@login_required
def my_schedule():
    """Emploi du temps pour un étudiant (filtré par sa classe)."""
    if session.get('user_role') != 'student':
        flash('Accès réservé aux étudiants.', 'danger')
        return redirect(url_for('courses.list'))
    student = get_student_by_email(session['user_email'])
    if not student:
        flash('Étudiant non trouvé.', 'danger')
        return redirect(url_for('dashboard.index'))
    all_courses = list_courses()
    if student.get('class_id'):
        courses = [c for c in all_courses if c['class_id'] == student['class_id']]
    else:
        courses = []
        flash('Vous n\'êtes affecté à aucune classe.', 'info')
    return render_template('courses/my_schedule.html', courses=courses)

@courses_bp.route('/teacher_schedule')
@login_required
def teacher_schedule():
    """Emploi du temps pour un enseignant (filtré par ses cours)."""
    if session.get('user_role') != 'teacher':
        flash('Accès réservé aux enseignants.', 'danger')
        return redirect(url_for('courses.list'))
    teacher = get_teacher_by_email(session['user_email'])
    if not teacher:
        flash('Enseignant non trouvé.', 'danger')
        return redirect(url_for('dashboard.index'))
    all_courses = list_courses()
    courses = [c for c in all_courses if c['teacher_id'] == teacher['id']]
    return render_template('courses/teacher_schedule.html', courses=courses)