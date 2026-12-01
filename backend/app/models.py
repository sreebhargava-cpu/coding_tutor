from .time_utils import utcnow
from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from datetime import datetime
from .database import Base


class Problem(Base):
    __tablename__ = "problems"

    id = Column(String(50), primary_key=True, index=True)
    owner_id = Column(String(64), nullable=True, index=True)
    title = Column(String(150), nullable=False)
    difficulty = Column(String(20), nullable=False)  # Beginner, Intermediate, Advanced
    category = Column(
        String(50), nullable=False
    )  # Variables, Conditions, Loops, Lists, etc.
    description = Column(Text, nullable=False)
    learning_objective = Column(Text, nullable=False)
    starter_code = Column(Text, nullable=False)
    function_name = Column(String(80), nullable=False)
    test_cases = Column(Text, nullable=False)  # JSON string of test cases
    solution_approach = Column(Text, nullable=False)  # Context for AI tutor
    edge_cases = Column(Text, nullable=True)  # JSON string of edge cases
    order_index = Column(Integer, default=0)
    is_preset = Column(Boolean, default=True)
    hints = Column(Text, nullable=True)  # JSON string: array of 3 hint strings

    attempts = relationship(
        "Attempt", back_populates="problem", cascade="all, delete-orphan"
    )


class Attempt(Base):
    __tablename__ = "attempts"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(String(64), nullable=False, index=True, default="legacy")
    reflection = Column(Text, default="")
    problem_id = Column(String(50), ForeignKey("problems.id"), nullable=False)
    code = Column(Text, nullable=False)
    status = Column(
        String(30), nullable=False
    )  # passed, wrong_answer, runtime_error, syntax_error
    error_type = Column(String(80), nullable=True)  # IndexError, TypeError, etc.
    error_message = Column(Text, nullable=True)
    error_line = Column(Integer, nullable=True)
    bug_category = Column(
        String(50), nullable=True
    )  # indexing, loops, conditions, etc.
    passed_tests = Column(Integer, default=0)
    total_tests = Column(Integer, default=0)
    execution_time_ms = Column(Float, default=0.0)
    hints_used = Column(Integer, default=0)
    is_solved = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utcnow)

    problem = relationship("Problem", back_populates="attempts")


class Weakness(Base):
    __tablename__ = "weaknesses"
    __table_args__ = (UniqueConstraint("user_id", "category"),)

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(String(64), nullable=False, index=True, default="legacy")
    category = Column(String(50), index=True, nullable=False)
    display_name = Column(String(80), nullable=False)
    mistake_count = Column(Integer, default=0)
    last_occurred = Column(DateTime, default=utcnow)


class TutorInteraction(Base):
    __tablename__ = "tutor_interactions"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(String(64), nullable=False, index=True, default="legacy")
    problem_id = Column(String(50), nullable=False)
    interaction_type = Column(
        String(30), nullable=False
    )  # hint, explain_error, explain_concept, quality, edge_case
    hint_level = Column(Integer, nullable=True)  # 1, 2, 3
    student_code = Column(Text, nullable=False)
    ai_response = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utcnow)


class User(Base):
    __tablename__ = "users"
    id = Column(String(64), primary_key=True)
    username = Column(String(80), unique=True, nullable=False)
    display_name = Column(String(80), nullable=False)
    password_hash = Column(Text, nullable=False)
    role = Column(String(20), nullable=False, default="learner")


class LoginSession(Base):
    __tablename__ = "login_sessions"
    token_hash = Column(String(64), primary_key=True)
    user_id = Column(String(64), ForeignKey("users.id"), nullable=False)
    expires_at = Column(DateTime, nullable=False)


class MistakeNote(Base):
    __tablename__ = "mistake_notes"
    __table_args__ = (UniqueConstraint("user_id", "problem_id", "category"),)
    id = Column(Integer, primary_key=True)
    user_id = Column(String(64), nullable=False, index=True)
    problem_id = Column(String(50), nullable=False)
    category = Column(String(50), nullable=False)
    note = Column(Text, default="")
    occurrences = Column(Integer, default=1)
    review_count = Column(Integer, default=0)
    due_at = Column(DateTime, default=utcnow)


class Classroom(Base):
    __tablename__ = "classrooms"
    id = Column(String(64), primary_key=True)
    teacher_id = Column(String(64), nullable=False, index=True)
    name = Column(String(100), nullable=False)
    join_code = Column(String(32), unique=True, nullable=False)


class Membership(Base):
    __tablename__ = "memberships"
    __table_args__ = (UniqueConstraint("classroom_id", "user_id"),)
    id = Column(Integer, primary_key=True)
    classroom_id = Column(String(64), ForeignKey("classrooms.id"), nullable=False)
    user_id = Column(String(64), ForeignKey("users.id"), nullable=False)


class Assignment(Base):
    __tablename__ = "assignments"
    id = Column(Integer, primary_key=True)
    classroom_id = Column(String(64), ForeignKey("classrooms.id"), nullable=False)
    problem_id = Column(String(50), ForeignKey("problems.id"), nullable=False)
    title = Column(String(120), nullable=False)
    due_at = Column(DateTime, nullable=True)
