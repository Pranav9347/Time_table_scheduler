import psycopg2
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

def get_connection():
    # Get database credentials from environment variables
    conn = psycopg2.connect(
        host=os.getenv("DB_HOST"),
        database=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD")
    )
    if conn and conn.status == psycopg2.extensions.STATUS_READY:
        print("Connected to the database successfully!")
    return conn

def fetch_course_sets():
    conn = get_connection()
    cursor = conn.cursor()

    # 1. Get course_ids for each time preference from the views
    cursor.execute("SELECT course_id FROM morning_courses;")
    morning_courses = {row[0] for row in cursor.fetchall()}

    cursor.execute("SELECT course_id FROM afternoon_courses;")
    afternoon_courses = {row[0] for row in cursor.fetchall()}

    cursor.execute("SELECT course_id FROM evening_courses;")
    evening_courses = {row[0] for row in cursor.fetchall()}

    print("Morning Courses:", morning_courses)
    print("Afternoon Courses:", afternoon_courses)
    print("Evening Courses:", evening_courses)

    # 2. Get course_ids for each department-year combination (16 sets: 4 depts x 4 years)
    # First, fetch departments from the departments table.
    cursor.execute("SELECT dep_id, dep_name FROM departments;")
    departments = cursor.fetchall()  # Each row is (dep_id, dep_name)

    # Define the possible years as given in the courses table.
    years = ['1st', '2nd', '3rd', '4th']
    dept_year_courses = {}  # key: (dep_name, year), value: set of course_ids

    for dep_id, dep_name in departments:
        for year in years:
            query = "SELECT course_id FROM courses WHERE of_dep = %s AND year = %s;"
            cursor.execute(query, (dep_id, year))
            course_ids = {row[0] for row in cursor.fetchall()}
            dept_year_courses[(dep_name, year)] = course_ids

    for key, value in dept_year_courses.items():
        print(f"Department {key[0]}, Year {key[1]}: {value}")

    # 3. Get the set of courses taught by each professor.
    cursor.execute("SELECT faculty_id, name FROM faculty;")
    professors = cursor.fetchall()  # Each row is (faculty_id, name)
    prof_courses = {}  # key: (faculty_id, professor_name), value: set of course_ids

    for faculty_id, name in professors:
        query = "SELECT course_id FROM courses WHERE of_faculty = %s;"
        cursor.execute(query, (faculty_id,))
        course_ids = {row[0] for row in cursor.fetchall()}
        prof_courses[(faculty_id, name)] = course_ids

    for key, value in prof_courses.items():
        print(f"Professor {key[1]} (ID {key[0]}): {value}")

    # Fetch three_credit_theory_courses and four_credit_theory_courses
    cursor.execute("SELECT course_id FROM courses WHERE credits = 3 AND course_type = 'theory';")
    three_credit_theory_courses = {row[0] for row in cursor.fetchall()}

    cursor.execute("SELECT course_id FROM courses WHERE credits = 4 AND course_type = 'theory';")
    four_credit_theory_courses = {row[0] for row in cursor.fetchall()}

    print("Three Credit Theory Courses:", three_credit_theory_courses)
    print("Four Credit Theory Courses:", four_credit_theory_courses)

    # Close connection
    cursor.close()
    conn.close()

    # Return all collected sets/dictionaries
    return morning_courses, afternoon_courses, evening_courses, dept_year_courses, prof_courses

if __name__ == "__main__":
    sets = fetch_course_sets()

