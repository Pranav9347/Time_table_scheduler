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

def fetch_data():
    conn = get_connection()
    cursor = conn.cursor()
    
    # 1. Time preference sets (views)
    cursor.execute("SELECT course_id FROM morning_courses;")
    morning_courses = {row[0] for row in cursor.fetchall()}

    cursor.execute("SELECT course_id FROM afternoon_courses;")
    afternoon_courses = {row[0] for row in cursor.fetchall()}

    cursor.execute("SELECT course_id FROM evening_courses;")
    evening_courses = {row[0] for row in cursor.fetchall()}

    # 2. Department-Year sets (16 sets: 4 depts x 4 years)
    cursor.execute("SELECT dep_id, dep_name FROM departments;")
    dep_map = {row[0]: row[1] for row in cursor.fetchall()}  # mapping dep_id -> dep_name

    years = ['1st', '2nd', '3rd', '4th']
    dept_year_courses = {}  # key: (dep_name, year) -> set of course_ids
    for dep_id, dep_name in dep_map.items():
        for year in years:
            query = "SELECT course_id FROM courses WHERE of_dep = %s AND year = %s;"
            cursor.execute(query, (dep_id, year))
            course_ids = {row[0] for row in cursor.fetchall()}
            dept_year_courses[(dep_name, year)] = course_ids

    # 3. Professor course sets (one set per professor)
    cursor.execute("SELECT faculty_id, name FROM faculty;")
    prof_info = cursor.fetchall()
    prof_courses = {}  # key: (faculty_id, name) -> set of course_ids
    for faculty_id, name in prof_info:
        query = "SELECT course_id FROM courses WHERE of_faculty = %s;"
        cursor.execute(query, (faculty_id,))
        course_ids = {row[0] for row in cursor.fetchall()}
        prof_courses[(faculty_id, name)] = course_ids

    # 4. Three-credit theory courses and four-credit theory courses
    cursor.execute("SELECT course_id FROM courses WHERE credits = 3 AND course_type = 'theory';")
    three_credit_theory_courses = {row[0] for row in cursor.fetchall()}

    cursor.execute("SELECT course_id FROM courses WHERE credits = 4 AND course_type = 'theory';")
    four_credit_theory_courses = {row[0] for row in cursor.fetchall()}

    # 5. Lab courses (to use in lab constraints)
    cursor.execute("SELECT course_id FROM courses WHERE course_type = 'lab';")
    lab_courses = {row[0] for row in cursor.fetchall()}
    
    # 6. Fetch course attributes needed for credit constraint and lab mapping:
    #    We'll build a dictionary: course_id -> (credits, of_dep, year, course_type)
    cursor.execute("SELECT course_id, credits, of_dep, year, course_type FROM courses;")
    course_attr = {}
    for course_id, credits, of_dep, year, course_type in cursor.fetchall():
        # Use the department name instead of id for clarity in lab constraint.
        dep_name = dep_map.get(of_dep, "Unknown")
        course_attr[course_id] = {'credits': credits, 'dep': dep_name, 'year': year, 'type': course_type}
    
    cursor.close()
    conn.close()
    
    return {
        'morning_courses': morning_courses,
        'afternoon_courses': afternoon_courses,
        'evening_courses': evening_courses,
        'dept_year_courses': dept_year_courses,
        'prof_courses': prof_courses,
        'three_credit_theory_courses': three_credit_theory_courses,
        'four_credit_theory_courses': four_credit_theory_courses,
        'lab_courses': lab_courses,
        'course_attr': course_attr
    }

def write_lp_model(data, filename="model.lp"):
    """
    Writes the full MILP model to a .lp file in CPLEX format.
    The model includes the objective function and all constraints as described.
    """
    lines = []
    # --- Objective Function ---
    # Format: maximize weighted sum over courses scheduled in preferred slots.
    lines.append("Maximize")
    obj_terms = []

    # Morning: slots 1-3, weight 2 (only courses in morning_courses)
    for i in data['morning_courses']:
        for j in range(1, 6):
            for k in range(1, 4):
                obj_terms.append(f"2 X_{i}_{j}_{k}")
    # Afternoon: slots 4-5, weight 5 (only courses in afternoon_courses)
    for i in data['afternoon_courses']:
        for j in range(1, 6):
            for k in range(4, 6):
                obj_terms.append(f"5 X_{i}_{j}_{k}")
    # Evening: slots 6-8, weight 1 (only courses in evening_courses)
    for i in data['evening_courses']:
        for j in range(1, 6):
            for k in range(6, 9):
                obj_terms.append(f"X_{i}_{j}_{k}")
    # Write objective function in one line (use " + " to join terms)
    lines.append(" obj: " + " + ".join(obj_terms))
    lines.append("")

    # --- Subject To: Constraints ---
    lines.append("Subject To")
    constraint_count = 1

    # 1. Credit Constraint: for each course i, sum_{j,k} X_{ijk} = credits(i)
    for i, attr in data['course_attr'].items():
        terms = []
        for j in range(1, 6):
            for k in range(1, 9):
                terms.append(f"X_{i}_{j}_{k}")
        eq = " + ".join(terms)
        # If the course is a lab, set RHS to 1, otherwise use the course's credit value.
        rhs = 1 if attr['type'] == 'lab' else attr['credits']
        lines.append(f" c{constraint_count}: {eq} = {rhs}")
        constraint_count += 1

    # 2. Daily Schedule Constraint: for each course i and day j, sum_{k} X_{ijk} <= 1
    for i in data['course_attr'].keys():
        for j in range(1, 6):
            terms = []
            for k in range(1, 9):
                terms.append(f"X_{i}_{j}_{k}")
            eq = " + ".join(terms)
            lines.append(f" c{constraint_count}: {eq} <= 1")
            constraint_count += 1

    # 3. Department Constraint: for each dept-year set, for each day j and slot k, sum_{i in set} X_{ijk} <= 1
    for (dep, year), course_set in data['dept_year_courses'].items():
        for j in range(1, 6):
            for k in range(1, 9):
                if course_set:
                    terms = [f"X_{i}_{j}_{k}" for i in course_set]
                    eq = " + ".join(terms)
                    lines.append(f" c{constraint_count}: {eq} <= 1")
                    constraint_count += 1

    # 4. Professor Constraint: for each professor, for each day j and slot k, sum_{i in set} X_{ijk} <= 1
    for (prof_id, prof_name), course_set in data['prof_courses'].items():
        for j in range(1, 6):
            for k in range(1, 9):
                if course_set:
                    terms = [f"X_{i}_{j}_{k}" for i in course_set]
                    eq = " + ".join(terms)
                    lines.append(f" c{constraint_count}: {eq} <= 1")
                    constraint_count += 1

    # 5. Lab Hours Constraint:
    # For each lab course i (in lab_courses) and for each day j and for each slot k <=6:
    # X_{ijk} + sum_{k' = k+1}^{k+2} sum_{i' in dept-year of course i, i' != i} X_{i'jk'} <= 1
    for i in data['lab_courses']:
        # Find department and year for this lab course.
        attr = data['course_attr'][i]
        dep, year = attr['dep'], attr['year']
        # Get set of courses in the same dept-year (excluding i)
        same_dept_year = data['dept_year_courses'].get((dep, year), set()).difference({i})
        for j in range(1, 6):
            for k in range(1, 7):  # k <= 6 to allow k+1 and k+2
                term_main = f"X_{i}_{j}_{k}"
                other_terms = []
                for kprime in [k+1, k+2]:
                    # Sum over courses in the same dept-year, except i.
                    for i_prime in same_dept_year:
                        other_terms.append(f"X_{i_prime}_{j}_{kprime}")
                terms = [term_main] + other_terms
                eq = " + ".join(terms)
                lines.append(f" c{constraint_count}: {eq} <= 1")
                constraint_count += 1

    # 6. Lab Schedule Constraint: for each lab course i, for each day j: X_{i}_{j}_{7} + X_{i}_{j}_{8} = 0
    for i in data['lab_courses']:
        for j in range(1, 6):
            lines.append(f" c{constraint_count}: X_{i}_{j}_7 + X_{i}_{j}_8 = 0")
            constraint_count += 1

    lines.append("")

    # --- Bounds ---
    lines.append("Bounds")
    # All decision variables are binary so bounds are implicit (0<=X<=1)
    # You may list them explicitly if desired.
    lines.append("")

    # --- Binaries ---
    lines.append("Binaries")
    # List all decision variables X_i_j_k
    for i in data['course_attr'].keys():
        for j in range(1, 6):
            for k in range(1, 9):
                lines.append(f" X_{i}_{j}_{k}")
    lines.append("")

    lines.append("End")

    # Write the .lp file
    with open(filename, "w") as f:
        for line in lines:
            f.write(line + "\n")
    print(f"Model written to {filename}")

if __name__ == "__main__":
    data = fetch_data()
    write_lp_model(data, filename="model1.lp")
