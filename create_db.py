from smart_app import Course, app, db


COURSES = [
    ("Python for Beginners", "Programming", "Beginner", "Visual", "Learn Python using interactive video lectures and diagrams."),
    ("Advanced Data Structures", "Computer Science", "Advanced", "Read/Write", "In-depth documentation and coding exercises on trees and graphs."),
    ("Hands-on Web Development", "Programming", "Intermediate", "Kinesthetic", "Build 5 real-world projects using HTML, CSS, and JS."),
    ("Machine Learning Math", "Data Science", "Advanced", "Visual", "Visualizing linear algebra and calculus behind ML models."),
    ("Introduction to SQL", "Databases", "Beginner", "Kinesthetic", "Interactive terminal-based course to master database queries."),
    ("UX/UI Design Principles", "Design", "Beginner", "Visual", "Video case studies analyzing modern application layouts."),
]


def init_db():
    with app.app_context():
        db.drop_all()
        db.create_all()

        for title, category, difficulty, style_type, description in COURSES:
            db.session.add(
                Course(
                    title=title,
                    category=category,
                    difficulty=difficulty,
                    style_type=style_type,
                    description=description,
                )
            )

        db.session.commit()
        print("Database initialized successfully with dummy courses!")

if __name__ == '__main__':
    init_db()
