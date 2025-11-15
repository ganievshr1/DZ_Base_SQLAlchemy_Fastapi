from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel, ConfigDict
from typing import List, Optional
from sqlalchemy import create_engine, Column, Integer, String, Float, func
from sqlalchemy.orm import declarative_base, sessionmaker, Session
import csv
from collections import defaultdict

Base = declarative_base()


class Student(Base):
    __tablename__ = 'students'

    id = Column(Integer, primary_key=True, autoincrement=True)
    last_name = Column(String(50), nullable=False)
    first_name = Column(String(50), nullable=False)
    faculty = Column(String(50), nullable=False)
    course = Column(String(100), nullable=False)
    grade = Column(Integer, nullable=False)

    def __repr__(self):
        return f"<Student({self.last_name} {self.first_name}, {self.faculty}, {self.course}, {self.grade})>"


# Pydantic модели для валидации данных
class StudentCreate(BaseModel):
    last_name: str
    first_name: str
    faculty: str
    course: str
    grade: int


class StudentUpdate(BaseModel):
    last_name: Optional[str] = None
    first_name: Optional[str] = None
    faculty: Optional[str] = None
    course: Optional[str] = None
    grade: Optional[int] = None


class StudentResponse(BaseModel):
    id: int
    last_name: str
    first_name: str
    faculty: str
    course: str
    grade: int

    model_config = ConfigDict(from_attributes=True)


class CourseStatistics(BaseModel):
    course: str
    count: int
    average: float
    min: int
    max: int


class FacultyStatistics(BaseModel):
    total_students: int
    total_records: int
    average_grade: float
    min_grade: int
    max_grade: int


class StudentDatabase:
    def __init__(self, db_url='sqlite:///students.db'):
        self.engine = create_engine(db_url)
        Base.metadata.create_all(self.engine)
        Session = sessionmaker(bind=self.engine)
        self.session = Session()

    def get_db_session(self):
        return self.session

    def insert_student(self, last_name, first_name, faculty, course, grade):
        """Добавление одного студента в базу данных"""
        student = Student(
            last_name=last_name,
            first_name=first_name,
            faculty=faculty,
            course=course,
            grade=grade
        )
        self.session.add(student)
        self.session.commit()
        return student

    def insert_multiple_students(self, students_data):
        """Добавление нескольких студентов в базу данных"""
        students = []
        for data in students_data:
            student = Student(
                last_name=data['last_name'],
                first_name=data['first_name'],
                faculty=data['faculty'],
                course=data['course'],
                grade=data['grade']
            )
            students.append(student)

        self.session.add_all(students)
        self.session.commit()
        return students

    def get_all_students(self):
        """Получение всех студентов"""
        return self.session.query(Student).all()

    def get_student_by_id(self, student_id: int):
        """Получение студента по ID"""
        return self.session.query(Student).filter(Student.id == student_id).first()

    def get_students_by_faculty(self, faculty_name):
        """Получение списка студентов по названию факультета"""
        return self.session.query(Student).filter(Student.faculty == faculty_name).all()

    def get_unique_courses(self):
        """Получение списка уникальных курсов"""
        courses = self.session.query(Student.course).distinct().all()
        return [course[0] for course in courses]

    def get_average_grade_by_faculty(self, faculty_name):
        """Получение среднего балла по факультету"""
        result = self.session.query(
            Student.faculty,
            Student.course,
            Student.grade
        ).filter(Student.faculty == faculty_name).all()

        if not result:
            return 0

        total_grade = sum(grade for _, _, grade in result)
        return total_grade / len(result)

    def get_students_low_grades_by_course(self, course_name, threshold=30):
        """Получение списка студентов по выбранному курсу с оценкой ниже threshold баллов"""
        return self.session.query(Student).filter(
            Student.course == course_name,
            Student.grade < threshold
        ).all()

    def load_from_csv(self, file_path):
        """Загрузка данных из CSV файла"""
        students_data = []

        with open(file_path, 'r', encoding='utf-8') as file:
            csv_reader = csv.DictReader(file)

            for row in csv_reader:
                student_data = {
                    'last_name': row['Фамилия'],
                    'first_name': row['Имя'],
                    'faculty': row['Факультет'],
                    'course': row['Курс'],
                    'grade': int(row['Оценка'])
                }
                students_data.append(student_data)

        # Очищаем таблицу перед загрузкой новых данных
        self.session.query(Student).delete()
        self.session.commit()

        return self.insert_multiple_students(students_data)

    def get_student_count_by_faculty(self):
        """Получение количества студентов по факультетам"""
        result = self.session.query(
            Student.faculty,
            Student.last_name,
            Student.first_name
        ).distinct().all()

        faculty_count = defaultdict(int)

        for faculty, last_name, first_name in result:
            faculty_count[faculty] += 1

        return dict(faculty_count)

    def get_course_statistics(self, course_name):
        """Получение статистики по курсу"""
        grades = self.session.query(Student.grade).filter(
            Student.course == course_name
        ).all()

        if not grades:
            return None

        grades_list = [grade[0] for grade in grades]

        return {
            'course': course_name,
            'count': len(grades_list),
            'average': sum(grades_list) / len(grades_list),
            'min': min(grades_list),
            'max': max(grades_list)
        }

    def get_top_students_by_faculty(self, faculty_name, limit=5):
        """Получение топ студентов факультета по среднему баллу"""
        subquery = self.session.query(
            Student.last_name,
            Student.first_name,
            func.avg(Student.grade).label('avg_grade')
        ).filter(Student.faculty == faculty_name).group_by(
            Student.last_name, Student.first_name
        ).subquery()

        result = self.session.query(
            subquery.c.last_name,
            subquery.c.first_name,
            subquery.c.avg_grade
        ).order_by(subquery.c.avg_grade.desc()).limit(limit).all()

        return result

    def get_faculty_statistics(self):
        """Получение статистики по всем факультетам"""
        faculties = self.session.query(Student.faculty).distinct().all()
        statistics = {}

        for faculty in faculties:
            faculty_name = faculty[0]
            grades = self.session.query(Student.grade).filter(
                Student.faculty == faculty_name
            ).all()

            grades_list = [grade[0] for grade in grades]

            # Получаем количество уникальных студентов
            student_count = self.get_student_count_by_faculty().get(faculty_name, 0)

            statistics[faculty_name] = {
                'total_students': student_count,
                'total_records': len(grades_list),
                'average_grade': sum(grades_list) / len(grades_list) if grades_list else 0,
                'min_grade': min(grades_list) if grades_list else 0,
                'max_grade': max(grades_list) if grades_list else 0
            }

        return statistics

    # НОВЫЕ МЕТОДЫ ДЛЯ CRUD ОПЕРАЦИЙ

    def update_student(self, student_id: int, student_data: StudentUpdate):
        """Обновление данных студента"""
        student = self.get_student_by_id(student_id)
        if not student:
            return None

        update_data = student_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(student, field, value)

        self.session.commit()
        return student

    def delete_student(self, student_id: int):
        """Удаление студента по ID"""
        student = self.get_student_by_id(student_id)
        if not student:
            return False

        self.session.delete(student)
        self.session.commit()
        return True

    def delete_all_students(self):
        """Удаление всех студентов"""
        try:
            self.session.query(Student).delete()
            self.session.commit()
            return True
        except Exception:
            self.session.rollback()
            return False

    def close(self):
        """Закрытие соединения с базой данных"""
        self.session.close()


# Создаем экземпляр FastAPI
app = FastAPI(title="Student Management API", version="1.0.0")

# Создаем экземпляр базы данных
db = StudentDatabase()


# Dependency для получения сессии базы данных
def get_db():
    database = StudentDatabase()
    try:
        yield database
    finally:
        database.close()


# ЭНДПОЙНТЫ FASTAPI

@app.get("/")
async def root():
    return {"message": "Student Management API", "version": "1.0.0"}


# CRUD операции

@app.post("/students/", response_model=StudentResponse)
async def create_student(student: StudentCreate, db: StudentDatabase = Depends(get_db)):
    """Создание нового студента"""
    new_student = db.insert_student(
        last_name=student.last_name,
        first_name=student.first_name,
        faculty=student.faculty,
        course=student.course,
        grade=student.grade
    )
    return new_student


@app.get("/students/", response_model=List[StudentResponse])
async def read_all_students(db: StudentDatabase = Depends(get_db)):
    """Получение всех студентов"""
    students = db.get_all_students()
    return students


@app.get("/students/{student_id}", response_model=StudentResponse)
async def read_student(student_id: int, db: StudentDatabase = Depends(get_db)):
    """Получение студента по ID"""
    student = db.get_student_by_id(student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    return student


@app.put("/students/{student_id}", response_model=StudentResponse)
async def update_student(student_id: int, student_data: StudentUpdate, db: StudentDatabase = Depends(get_db)):
    """Обновление данных студента"""
    updated_student = db.update_student(student_id, student_data)
    if not updated_student:
        raise HTTPException(status_code=404, detail="Student not found")
    return updated_student


@app.delete("/students/{student_id}")
async def delete_student(student_id: int, db: StudentDatabase = Depends(get_db)):
    """Удаление студента"""
    success = db.delete_student(student_id)
    if not success:
        raise HTTPException(status_code=404, detail="Student not found")
    return {"message": "Student deleted successfully"}


# Специальные эндпойнты

@app.get("/students/faculty/{faculty_name}", response_model=List[StudentResponse])
async def read_students_by_faculty(faculty_name: str, db: StudentDatabase = Depends(get_db)):
    """Получение студентов по факультету"""
    students = db.get_students_by_faculty(faculty_name)
    return students


@app.get("/courses/", response_model=List[str])
async def read_unique_courses(db: StudentDatabase = Depends(get_db)):
    """Получение списка уникальных курсов"""
    courses = db.get_unique_courses()
    return courses


@app.get("/statistics/faculty/{faculty_name}")
async def read_faculty_average_grade(faculty_name: str, db: StudentDatabase = Depends(get_db)):
    """Получение среднего балла по факультету"""
    avg_grade = db.get_average_grade_by_faculty(faculty_name)
    return {"faculty": faculty_name, "average_grade": round(avg_grade, 2)}


@app.get("/statistics/course/{course_name}", response_model=CourseStatistics)
async def read_course_statistics(course_name: str, db: StudentDatabase = Depends(get_db)):
    """Получение статистики по курсу"""
    stats = db.get_course_statistics(course_name)
    if not stats:
        raise HTTPException(status_code=404, detail="Course not found")
    return stats


@app.get("/statistics/faculties/")
async def read_all_faculty_statistics(db: StudentDatabase = Depends(get_db)):
    """Получение статистики по всем факультетам"""
    stats = db.get_faculty_statistics()
    return stats


@app.get("/students/low-grades/{course_name}", response_model=List[StudentResponse])
async def read_low_grade_students(course_name: str, threshold: int = 30, db: StudentDatabase = Depends(get_db)):
    """Получение студентов с низкими оценками по курсу"""
    students = db.get_students_low_grades_by_course(course_name, threshold)
    return students


@app.get("/top-students/{faculty_name}")
async def read_top_students(faculty_name: str, limit: int = 5, db: StudentDatabase = Depends(get_db)):
    """Получение топ студентов факультета"""
    top_students = db.get_top_students_by_faculty(faculty_name, limit)
    return [
        {
            "last_name": last_name,
            "first_name": first_name,
            "average_grade": round(avg_grade, 2)
        }
        for last_name, first_name, avg_grade in top_students
    ]


@app.post("/students/load-csv/")
async def load_students_from_csv(db: StudentDatabase = Depends(get_db)):
    """Загрузка данных из CSV файла"""
    try:
        students = db.load_from_csv('students.csv')
        return {"message": f"Successfully loaded {len(students)} students from CSV"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading CSV: {str(e)}")


@app.delete("/students/")
async def delete_all_students(db: StudentDatabase = Depends(get_db)):
    """Удаление всех студентов"""
    success = db.delete_all_students()
    if not success:
        raise HTTPException(status_code=500, detail="Error deleting all students")
    return {"message": "All students deleted successfully"}


# Теперь вы можете протестировать API!

if __name__ == "__main__":
    import uvicorn

    # Запуск FastAPI сервера
    print("Запуск FastAPI сервера...")
    print("Документация API доступна по адресу: http://localhost:8000/docs")
    uvicorn.run(app, host="0.0.0.0", port=8000)