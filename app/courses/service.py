from datetime import datetime, timedelta
from app.data import load_data, save_data
from app.teachers.service import get_teacher_by_id
from app.classes.service import get_class_by_id
from app.rooms.service import get_room_by_id

COURSES_FILE = 'courses.json'

def _load_courses():
    return load_data(COURSES_FILE)

def _save_courses(courses):
    save_data(COURSES_FILE, courses)

def _check_conflicts(start_dt, duration, teacher_id=None, class_id=None, room_id=None, exclude_course_id=None):
    """Retourne (bool, message)"""
    courses = _load_courses()
    start = start_dt
    end = start_dt + timedelta(minutes=duration)

    for c in courses:
        if exclude_course_id and c['id'] == exclude_course_id:
            continue
        c_start = datetime.fromisoformat(c['start_datetime'])
        c_end = c_start + timedelta(minutes=c['duration'])

        if start < c_end and end > c_start:
            if teacher_id and c['teacher_id'] == teacher_id:
                return True, f"Conflit avec le cours '{c['title']}' pour ce professeur."
            if class_id and c['class_id'] == class_id:
                return True, f"Conflit avec le cours '{c['title']}' pour cette classe."
            if room_id and c.get('room_id') == room_id:
                return True, f"Conflit avec le cours '{c['title']}' pour cette salle."
    return False, ""

def add_course(title, teacher_id, class_id, start_datetime, duration, mode, room_id=None):
    teacher = get_teacher_by_id(teacher_id)
    if not teacher:
        raise ValueError("Enseignant introuvable")
    class_obj = get_class_by_id(class_id)
    if not class_obj:
        raise ValueError("Classe introuvable")

    if mode == "Présentiel":
        if not room_id:
            raise ValueError("Une salle est obligatoire en présentiel")
        room = get_room_by_id(room_id)
        if not room:
            raise ValueError("Salle introuvable")
    else:
        room_id = None

    conflict, msg = _check_conflicts(
        start_datetime, duration,
        teacher_id=teacher_id,
        class_id=class_id,
        room_id=room_id
    )
    if conflict:
        raise ValueError(msg)

    courses = _load_courses()
    new_id = max([c['id'] for c in courses], default=0) + 1
    course = {
        'id': new_id,
        'title': title,
        'teacher_id': teacher_id,
        'class_id': class_id,
        'start_datetime': start_datetime.isoformat(),
        'duration': duration,
        'mode': mode,
        'room_id': room_id,
        'is_canceled': False,
        'ratings': [],            # Nouvelle fonctionnalité : évaluation des cours
        'attendance': []          # Nouvelle fonctionnalité : liste de présences
    }
    courses.append(course)
    _save_courses(courses)
    return course

def update_course(course_id, title=None, teacher_id=None, class_id=None,
                  start_datetime=None, duration=None, mode=None, room_id=None, is_canceled=None):
    courses = _load_courses()
    course = None
    for c in courses:
        if c['id'] == course_id:
            course = c
            break
    if not course:
        return None

    # Préparer les valeurs pour vérification de conflit
    new_teacher = teacher_id if teacher_id is not None else course['teacher_id']
    new_class = class_id if class_id is not None else course['class_id']
    new_start = start_datetime if start_datetime is not None else datetime.fromisoformat(course['start_datetime'])
    new_duration = duration if duration is not None else course['duration']
    new_mode = mode if mode is not None else course['mode']
    new_room = room_id if room_id is not None else course.get('room_id')

    if teacher_id and not get_teacher_by_id(teacher_id):
        raise ValueError("Enseignant introuvable")
    if class_id and not get_class_by_id(class_id):
        raise ValueError("Classe introuvable")
    if new_mode == "Présentiel":
        if not new_room:
            raise ValueError("Une salle est obligatoire en présentiel")
        if room_id and not get_room_by_id(room_id):
            raise ValueError("Salle introuvable")
    else:
        new_room = None

    conflict, msg = _check_conflicts(
        new_start, new_duration,
        teacher_id=new_teacher,
        class_id=new_class,
        room_id=new_room,
        exclude_course_id=course_id
    )
    if conflict:
        raise ValueError(msg)

    # Mise à jour
    if title is not None:
        course['title'] = title
    if teacher_id is not None:
        course['teacher_id'] = teacher_id
    if class_id is not None:
        course['class_id'] = class_id
    if start_datetime is not None:
        course['start_datetime'] = start_datetime.isoformat()
    if duration is not None:
        course['duration'] = duration
    if mode is not None:
        course['mode'] = mode
    if room_id is not None or (mode is not None and mode == "Distanciel"):
        course['room_id'] = new_room
    if is_canceled is not None:
        course['is_canceled'] = is_canceled

    _save_courses(courses)
    return course

def list_courses():
    courses = _load_courses()
    enriched = []
    french_days = {
        'Monday': 'Lundi',
        'Tuesday': 'Mardi',
        'Wednesday': 'Mercredi',
        'Thursday': 'Jeudi',
        'Friday': 'Vendredi',
        'Saturday': 'Samedi',
        'Sunday': 'Dimanche'
    }
    for c in courses:
        teacher = get_teacher_by_id(c['teacher_id'])
        teacher_name = teacher['name'] if teacher else 'Inconnu'
        class_obj = get_class_by_id(c['class_id'])
        class_name = class_obj['name'] if class_obj else 'Non définie'
        room_name = None
        if c.get('room_id'):
            room = get_room_by_id(c['room_id'])
            room_name = room['name'] if room else None

        ratings = c.get('ratings', [])
        avg_rating = round(sum(r['rating'] for r in ratings) / len(ratings), 1) if ratings else None

        start_dt = datetime.fromisoformat(c['start_datetime'])
        day = start_dt.strftime('%A')
        day_fr = french_days.get(day, day)
        time_str = start_dt.strftime('%H:%M')
        room_display = room_name if room_name else ('En ligne' if c['mode'] == 'Distanciel' else 'Non définie')
        enriched.append({
            'id': c['id'],
            'avg_rating': avg_rating,
            'ratings_count': len(ratings),
            'title': c['title'],
            'teacher_name': teacher_name,
            'teacher_id': c['teacher_id'],
            'class_name': class_name,
            'class_id': c['class_id'],
            'start_datetime': start_dt,
            'duration': c['duration'],
            'mode': c['mode'],
            'room_name': room_name,
            'room_id': c.get('room_id'),
            'is_canceled': c.get('is_canceled', False),
            'schedule': {
                'day': day_fr,
                'time': time_str,
                'room': room_display,
                'mode': c['mode']
            }
        })
    return enriched

def get_course_by_id(course_id):
    courses = _load_courses()
    for c in courses:
        if c['id'] == course_id:
            return c
    return None

def cancel_course(course_id):
    return update_course(course_id, is_canceled=True)

def delete_course(course_id):
    courses = _load_courses()
    courses = [c for c in courses if c['id'] != course_id]
    _save_courses(courses)


def add_course_rating(course_id, student_id, rating, comment=None):
    courses = _load_courses()
    for c in courses:
        if c['id'] == course_id:
            if 'ratings' not in c:
                c['ratings'] = []
            existing = next((r for r in c['ratings'] if r['student_id'] == student_id), None)
            if existing:
                existing['rating'] = rating
                existing['comment'] = comment or existing.get('comment')
                existing['submitted_at'] = datetime.now().isoformat()
            else:
                c['ratings'].append({
                    'student_id': student_id,
                    'rating': rating,
                    'comment': comment,
                    'submitted_at': datetime.now().isoformat()
                })
            _save_courses(courses)
            return True
    return False


def get_course_feedback(course_id):
    course = get_course_by_id(course_id)
    if course:
        return course.get('ratings', [])
    return []


def get_average_rating(course_id):
    ratings = get_course_feedback(course_id)
    if not ratings:
        return None
    return round(sum(r['rating'] for r in ratings) / len(ratings), 1)


def search_courses(title):
    courses = list_courses()
    if not title:
        return courses
    title = title.lower()
    return [c for c in courses if title in c['title'].lower()]

def get_courses_for_week(start_date):
    end_date = start_date + timedelta(days=7)
    courses = list_courses()
    week_courses = [c for c in courses if start_date <= c['start_datetime'] < end_date]
    week_courses.sort(key=lambda x: x['start_datetime'])
    return week_courses


def get_courses_by_teacher(teacher_id):
    return [c for c in list_courses() if c['teacher_id'] == teacher_id]
