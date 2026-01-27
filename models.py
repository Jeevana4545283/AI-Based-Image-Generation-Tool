from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class User(db.Model, UserMixin):
    __tablename__ = 'user'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    address = db.Column(db.Text, nullable=True)
    phone = db.Column(db.String(20), nullable=True)
    created_at = db.Column(db.DateTime, server_default=db.func.now())

    def __repr__(self):
        return f'<User {self.username}>'

    @property
    def password(self):
        raise AttributeError('Password is write-only')

    @password.setter
    def password(self, plaintext):
        self.password_hash = generate_password_hash(plaintext)

    def verify_password(self, plaintext):
        return check_password_hash(self.password_hash, plaintext)

    def get_id(self):
        # Prefix with 'U-' to differentiate from admin in session
        return f'U-{self.id}'

    @staticmethod
    def create_user(username, email, password):
        user = User(username=username, email=email)
        user.password = password  # hashes password
        db.session.add(user)
        db.session.commit()
        return user

    @staticmethod
    def get_user_by_username(username):
        return User.query.filter_by(username=username).first()

class GalleryImage(db.Model):
    __tablename__ = 'gallery_image'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    filename = db.Column(db.String(255), nullable=False)
    style = db.Column(db.String(50), nullable=True)
    image_data = db.Column(db.LargeBinary, nullable=False)
    uploaded_at = db.Column(db.DateTime, server_default=db.func.now())

    user = db.relationship("User", backref=db.backref("gallery_images", lazy=True))

    def __repr__(self):
        return f'<GalleryImage {self.filename} by User {self.user_id}>'

class Subscription(db.Model):
    __tablename__ = 'subscription'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    plan = db.Column(db.String(20), nullable=False)  # e.g., 'starter', 'standard', 'unlimited'
    start_date = db.Column(db.DateTime, default=datetime.utcnow)
    end_date = db.Column(db.DateTime)
    conversions_used = db.Column(db.Integer, default=0)
    active = db.Column(db.Boolean, default=True)

    user = db.relationship("User", backref=db.backref("subscriptions", lazy=True))

    def is_valid(self):
        return (
            self.active
            and self.end_date is not None
            and self.end_date > datetime.utcnow()
            and self.conversions_used < self.max_conversions()
        )

    def max_conversions(self):
        limits = {
            "starter": 15,
            "standard": 25,
            "unlimited": 10**9  # effectively unlimited
        }
        return limits.get(self.plan.lower(), 0)

    def increment_usage(self):
        if self.conversions_used < self.max_conversions():
            self.conversions_used += 1
            db.session.commit()
        if self.conversions_used >= self.max_conversions():
            self.active = False
            db.session.commit()
