def parse_solution_file(input_filename, output_filename):
    """
    Reads the solution.txt file, skipping the first two header lines,
    parses each subsequent line to extract the decision variable indices 
    and the assigned value (from Token 3), and writes SQL INSERT statements
    to an output file.
    """
    insert_queries = []
    with open(input_filename, "r") as f:
        lines = f.readlines()
    
    # Skip the first two header lines.
    for line in lines[2:]:
        line = line.strip()
        if not line:
            continue
        
        # Split by whitespace.
        tokens = line.split()
        # We expect at least 4 tokens: [Row, Column_name, Placeholder, Assignment, ...]
        if len(tokens) < 4:
            continue
        
        col_name = tokens[1]  # e.g. "X_4_1_1"
        try:
            assignment = int(tokens[3])
        except ValueError:
            # If the token is not an integer, skip this line.
            continue

        # Parse column name which is expected in the format X_i_j_k
        if col_name.startswith("X_"):
            parts = col_name[2:].split("_")
            if len(parts) == 3:
                try:
                    course_id = int(parts[0])
                    day_no = int(parts[1])
                    slot_no = int(parts[2])
                except ValueError:
                    continue  # Skip if conversion fails.
            else:
                continue
        else:
            continue

        # Generate an SQL INSERT statement.
        sql = (
            f"INSERT INTO timetable (course_id, day_no, slot_no, assignment) "
            f"VALUES ({course_id}, {day_no}, {slot_no}, {assignment});"
        )
        insert_queries.append(sql)
    
    # Write all the INSERT statements to the output file.
    with open(output_filename, "w") as out_file:
        for query in insert_queries:
            out_file.write(query + "\n")
    
    print(f"Written {len(insert_queries)} SQL INSERT queries to {output_filename}")

if __name__ == "__main__":
    # Adjust the file names as needed.
    parse_solution_file("solution1.txt", "insert_solution.sql")
