# badresume.py
# Sample poorly structured resume text for testing parsing and optimization in HireSense

BAD_RESUME_TEXT = """
********************************************************************************
                       === JOHN DOE - DEV & TECH GUY ===
********************************************************************************
Contact Info:
Phone: 9876543210 | Email: johnny_coder99@gmail.com
Address: 123 Sunshine Apartments, Near Metro Station, Block B, New Delhi, India
Socials: insta@johnny_code, twitter@johnnydev, github.com/johndoe123

--------------------------------------------------------------------------------
[ ABOUT ME / MY JOURNEY ]
I am a passionate computer science student who loves coding and learning new stuff. 
I have done many small projects and assignments during my college. Looking for a 
good company where I can grow my skills and get a high paying job in AI/ML or web dev.

--------------------------------------------------------------------------------
[ THINGS I KNOW / MY STACK ]
* Python: 9/10
* C++: 8/10
* Machine Learning: Intermediate
* Web Design: Advanced (HTML, CSS, JS, Bootstrap)
* Databases: MySQL, SQLite
* Soft Skills: Team player, Fast learner, Good communication, Problem solver

--------------------------------------------------------------------------------
[ STUFF I BUILT / PROJECTS ]

1. Weather Monitoring App
   - Made an app using Arduino and Python.
   - Used sensors to collect weather data like temperature and humidity.
   - Saved data into database and showed it on a webpage using charts.
   - It was very useful and appreciated by my professor.

2. Job Search Assistant
   - Used vector database and SQLite.
   - Built a script that searches job descriptions based on what user types.
   - Helped me learn how AI search works.

--------------------------------------------------------------------------------
[ WHERE I WORKED / EXPERIENCE ]

Role: Trainee / Intern
Company: Tech Solutions Pvt Ltd
Duration: A few months in 2025
- Worked on bug fixing in Python scripts.
- Helped the senior backend team with minor tasks.
- Learned about GitHub and databases.

--------------------------------------------------------------------------------
[ COLLEGE & SCHOOL ]

* Vellore Institute of Technology
  B.Tech Computer Science (2022 - Present)
  CGPA: 8.4

* St. Xavier Senior Secondary School
  12th Grade (CBSE) - 2022
  Percentage: 91%

********************************************************************************
References available upon request.
********************************************************************************
"""

if __name__ == "__main__":
    print("--- Loaded Bad Resume Text ---")
    print(BAD_RESUME_TEXT[:300] + "...\n[Truncated for Display]")