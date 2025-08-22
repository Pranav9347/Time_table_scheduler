import psycopg2
import pandas as pd
from tabulate import tabulate  # For better visual formatting in CLI
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

DB_CONFIG = {
    'host': os.getenv("DB_HOST"),
    'database': os.getenv("DB_NAME"),
    'user': os.getenv("DB_USER"),
    'password': os.getenv("DB_PASSWORD")
}

# 16 Department-Year Mappings
dept_year_courses = {
    ("Computer Science", "1st"): {1, 2, 9, 10, 16, 17, 22},
    ("Computer Science", "2nd"): {3, 4, 11, 12, 18, 23},
    ("Computer Science", "3rd"): {5, 6, 13, 14, 19, 20, 24},
    ("Computer Science", "4th"): {7, 8, 15, 21, 25},
    ("Electronics", "1st"): {34, 35, 41, 42, 47, 26, 27},
    ("Electronics", "2nd"): {36, 37, 43, 48, 28, 29},
    ("Electronics", "3rd"): {38, 39, 44, 45, 49, 30, 31},
    ("Electronics", "4th"): {32, 33, 40, 46, 50},
    ("Mechanical", "1st"): {66, 67, 72, 51, 52, 59, 60},
    ("Mechanical", "2nd"): {68, 73, 53, 54, 61, 62},
    ("Mechanical", "3rd"): {64, 69, 70, 74, 55, 56, 63},
    ("Mechanical", "4th"): {65, 71, 75, 57, 58},
    ("Smart Manufacturing", "1st"): {97, 76, 77, 84, 85, 91, 92},
    ("Smart Manufacturing", "2nd"): {98, 78, 79, 86, 87, 93},
    ("Smart Manufacturing", "3rd"): {99, 80, 81, 88, 89, 94, 95},
    ("Smart Manufacturing", "4th"): {96, 100, 82, 83, 90}
}

# Lab courses (which must be scheduled in afternoon slots)
lab_courses = {16, 17, 18, 19, 20, 41, 42, 43, 44, 45, 66, 67, 68, 69, 70, 91, 92, 93, 94, 95}

# Fetch timetable from PostgreSQL
def fetch_timetable():
    """Fetch the assigned timetable from PostgreSQL."""
    conn = psycopg2.connect(**DB_CONFIG)
    cursor = conn.cursor()
    
    query = "SELECT course_id, day_no, slot_no FROM timetable WHERE assignment = 1;"
    cursor.execute(query)
    timetable_data = cursor.fetchall()

    cursor.close()
    conn.close()
    
    return timetable_data  # List of tuples (course_id, day_no, slot_no)

# Generate 16 separate timetables
def generate_timetables(timetable_data):
    """
    Organizes the fetched data into 16 department-year based timetables.
    """
    # Initialize empty 5x8 timetable grids for each department-year
    timetables = {key: [["-" for _ in range(8)] for _ in range(5)] for key in dept_year_courses}

    # Fill in the timetable based on fetched data
    for course_id, day_no, slot_no in timetable_data:
        for (dept, year), course_set in dept_year_courses.items():
            if course_id in course_set:
                # Mark labs distinctly with "L" prefix
                course_label = f"L{course_id}" if course_id in lab_courses else f"C{course_id}"
                timetables[(dept, year)][day_no - 1][slot_no - 1] = course_label

    return timetables

# Display formatted timetable
def display_timetable(dept, year, timetable):
    """
    Prints a nicely formatted 5-day x 8-slot timetable for a given department-year.
    """
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
    slots = [f"Slot {i}" for i in range(1, 9)]
    
    df = pd.DataFrame(timetable, index=days, columns=slots)
    print(f"\nTimetable for {dept}, Year {year}:\n")
    print(tabulate(df, headers="keys", tablefmt="fancy_grid"))

# Main function to execute the script
def main():
    # Fetch timetable from the database
    timetable_data = fetch_timetable()
    
    # Generate structured timetables for all department-year combinations
    timetables = generate_timetables(timetable_data)
    
    # Display all 16 timetables
    for (dept, year), timetable in timetables.items():
        display_timetable(dept, year, timetable)

if __name__ == "__main__":
    main()
