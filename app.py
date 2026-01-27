import io
import base64
import os
import time
import numpy as np
import cv2
from PIL import Image
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
import requests
import json
import razorpay
import hmac
import hashlib
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
from flask_login import LoginManager, login_required, current_user
from models import Subscription

from models import db, Subscription, User, GalleryImage

from collections import Counter, defaultdict
from datetime import datetime, timedelta





# Attempt to import onnxruntime; handle gracefully if not installed
try:
    import onnxruntime as ort
except Exception:
    ort = None

# -----------------------
# Flask + DB setup
# -----------------------
# Flask app + DB setup
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_secret_key'  # change for production
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['MAX_CONTENT_LENGTH'] = 8 * 1024 * 1024  # 8 MB

db.init_app(app)  # initialize exactly once

from flask import Flask
from models import db  # Import the already created SQLAlchemy instance


from flask_migrate import Migrate

migrate = Migrate(app, db)






login_manager = LoginManager(app)
login_manager.login_view = 'home'

# -----------------------
# ONNX model initialization (robust)
# -----------------------
MODEL_PATH = os.path.join('models', 'AnimeGANv2_Hayao.onnx')

session = None
model_input_info = None  # dictionary to hold debug info, layout hint, etc.

if ort is not None:
    try:
        # prefer GPU if available
        providers = ['CUDAExecutionProvider', 'CPUExecutionProvider'] if ort.get_device() == 'GPU' else ['CPUExecutionProvider']
        if not os.path.exists(MODEL_PATH):
            app.logger.warning(f"ONNX model file not found at {MODEL_PATH}. AI styles will be unavailable.")
            session = None
        else:
            session = ort.InferenceSession(MODEL_PATH, providers=providers)
            # gather input info to make a best guess about layout
            inp = session.get_inputs()[0]
            inp_name = inp.name
            inp_shape = inp.shape  # may contain strings or None
            model_input_info = {
                'name': inp_name,
                'declared_shape': inp_shape
            }
            # try to detect whether declared shape is NCHW (channels at index 1)
            detected_layout = None
            try:
                for i, val in enumerate(inp_shape):
                    try:
                        if int(val) == 3:
                            # if 3 appears at index 1 -> likely NCHW
                            # if 3 appears at index 3 -> likely NHWC
                            if i == 1:
                                detected_layout = 'NCHW'
                            elif i == 3:
                                detected_layout = 'NHWC'
                            break
                    except Exception:
                        continue
            except Exception:
                detected_layout = None
            model_input_info['detected_layout'] = detected_layout
            app.logger.info(f"ONNX model loaded. Input info: {model_input_info}")
    except Exception as e:
        session = None
        app.logger.warning("Failed to load ONNX model (AI styles disabled). Error: %s", str(e))
else:
    app.logger.warning("onnxruntime not installed. AI ONNX style disabled.")
    
    # Example: initial default prices for art styles




# -----------------------
# Database models
# -----------------------



    




class Admin(db.Model, UserMixin):
    __tablename__ = 'admin'  # use 'admin' to distinguish table if needed

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(150), nullable=False)
    created_at = db.Column(db.DateTime, server_default=db.func.now())

    def get_id(self):
        # Prefix with 'A-' to differentiate from users
        return f'A-{self.id}'







class Feedback(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    q1 = db.Column(db.String(64))
    q2 = db.Column(db.String(64))
    q3 = db.Column(db.String(64))
    q4 = db.Column(db.String(64))
    q5 = db.Column(db.String(64))
    q6 = db.Column(db.String(64))
    q7 = db.Column(db.String(64))
    q8 = db.Column(db.String(64))
    q9 = db.Column(db.String(255))
    feedback_text = db.Column(db.Text)
    rating = db.Column(db.Integer)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship('User', backref='feedbacks')





@login_manager.user_loader
def load_user(user_id):
    if not user_id:
        return None

    user_type, _, id_str = user_id.partition("-")
    if not id_str.isdigit():
        return None

    uid = int(id_str)
    if user_type == "U":
        return User.query.get(uid)
    elif user_type == "A":
        return Admin.query.get(uid)
    return None




@app.route('/admin_login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form.get('username').strip()
        password = request.form.get('password')
        print(f"Trying admin login for: {username}")
        admin = Admin.query.filter_by(username=username).first()
        if admin:
            print("Found admin, verifying password...")
            if check_password_hash(admin.password, password):
                print("Password correct, logging in.")
                login_user(admin)
                return redirect(url_for('admin_dashboard'))
            else:
                print("Wrong password provided.")
        else:
            print("Admin user not found.")
        flash("Invalid admin credentials.", "danger")
        return redirect(url_for('admin_login'))
    return render_template('admin_login.html')





  

@app.route('/admin/dashboard', methods=['GET'])
@login_required
def admin_dashboard():
    if not isinstance(current_user, Admin):
        flash("Unauthorized access", "danger")
        return redirect(url_for('home'))

    # Fetch all users and all images
    users = User.query.order_by(User.created_at.desc()).all()
    images = GalleryImage.query.all()
    
    total_users = len(users)
    total_conversions = len(images)

    # Active users: those who converted images in last 7 days
    one_week_ago = datetime.utcnow() - timedelta(days=7)
    active_user_ids = {img.user_id for img in images if img.uploaded_at and img.uploaded_at > one_week_ago}
    active_users = len(active_user_ids)

    # Gather growth data (users joined per day for last 7 days)
    user_reg_dates = defaultdict(int)
    for user in users:
        if user.created_at:
            reg_date = user.created_at.date()
            if reg_date >= one_week_ago.date():
                user_reg_dates[reg_date] += 1
                
    user_growth_dates = [ (one_week_ago.date() + timedelta(days=i)).strftime("%b %d") for i in range(7) ]
    user_growth_counts = [ user_reg_dates.get(one_week_ago.date() + timedelta(days=i), 0) for i in range(7) ]

    # Mapping prices for revenue calculation
    price_map = {
        "Starter Pack": 600,
        "Standard Pack": 1500,
        "Unlimited Pack": 8999,
    }

    # Calculate total revenue from active subscriptions
    subscriptions = Subscription.query.filter_by(active=True).all()
    total_revenue = sum(price_map.get(sub.plan, 0) for sub in subscriptions)

    # Count active subscriptions for each plan
    plan_names = ["Starter Pack", "Standard Pack", "Unlimited Pack"]
    plan_usage = {
        plan_name: Subscription.query.filter_by(plan=plan_name, active=True).count()
        for plan_name in plan_names
    }

    # Prepare plans info for rendering
    plans = [
        {
            "title": "Starter Pack",
            "price": "600",
            "limit": "15 conversions",
            "active_subscriptions": plan_usage.get("Starter Pack", 0),
            "highlight": False,
        },
        {
            "title": "Standard Pack",
            "price": "1500",
            "limit": "25 conversions",
            "active_subscriptions": plan_usage.get("Standard Pack", 0),
            "highlight": True,
        },
        {
            "title": "Unlimited Pack",
            "price": "8999",
            "limit": "Unlimited",
            "active_subscriptions": plan_usage.get("Unlimited Pack", 0),
            "highlight": False,
        },
    ]

    # Get 10 most recent users for display
    recent_users = users[:10]

    # Calculate popular image transformation styles
    # Prepare a dict of style -> count
    style_counts = defaultdict(int)
    for img in images:
        if img.style:
            style_counts[img.style] += 1
    # Sort descending by count and prepare list of tuples
    popular_styles = sorted(style_counts.items(), key=lambda x: x[1], reverse=True)

    # Pass current year for footer
    now = datetime.utcnow()

    return render_template(
        'admin_dashboard.html',
        total_users=total_users,
        active_users=active_users,
        total_conversions=total_conversions,
        total_revenue=total_revenue,
        plans=plans,
        recent_users=recent_users,
        popular_styles=popular_styles,
        user_growth_dates=user_growth_dates,
        user_growth_counts=user_growth_counts,
        now=now
    )


# -----------------------
# Utilities
# -----------------------
def get_initials(username):
    parts = username.strip().split()
    
    # Take first letter of first name + first letter of second name
    if len(parts) >= 2:
        return (parts[0][0] + parts[1][0]).upper()
    return username[:2].upper()



def load_image_from_bytes(image_bytes):
    pil_img = Image.open(io.BytesIO(image_bytes)).convert('RGB')
    return np.array(pil_img)[:, :, ::-1]  # PIL returns RGB -> convert to BGR for OpenCV


# -----------------------
# Stylization functions (unchanged, preserved logic)
# -----------------------
def ghibli_style(img):
    h, w = img.shape[:2]
    max_dim = 1080
    if max(h, w) > max_dim:
        scale = max_dim / max(h, w)
        img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    smooth = cv2.edgePreservingFilter(img, flags=1, sigma_s=60, sigma_r=0.4)
    lab = cv2.cvtColor(smooth, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    l = cv2.add(l, 8)
    a = cv2.add(a, 6)
    b = cv2.add(b, 12)
    pastel = cv2.merge([l, a, b])
    pastel = cv2.cvtColor(pastel, cv2.COLOR_LAB2BGR)
    Z = pastel.reshape((-1, 3)).astype(np.float32)
    K = 16
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 15, 1.0)
    _, labels, centers = cv2.kmeans(Z, K, None, criteria, 3, cv2.KMEANS_RANDOM_CENTERS)
    centers = np.uint8(centers)
    flat = centers[labels.flatten()].reshape(pastel.shape)
    flat = cv2.bilateralFilter(flat, d=9, sigmaColor=50, sigmaSpace=50)
    gray = cv2.cvtColor(smooth, cv2.COLOR_BGR2GRAY)
    edges = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, 9, 2)
    edges = cv2.medianBlur(edges, 5)
    edges_col = cv2.cvtColor(edges, cv2.COLOR_GRAY2BGR)
    outline = cv2.addWeighted(flat, 0.9, edges_col, 0.1, 0)
    blur = cv2.GaussianBlur(outline, (0, 0), sigmaX=3)
    glow = cv2.addWeighted(outline, 1.0, blur, 0.25, 0)
    hsv = cv2.cvtColor(glow, cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[..., 1] = np.clip(hsv[..., 1] * 1.15, 0, 255)
    final = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)
    return final


def cartoonize_image(img, max_dim=800, ksize_blur=7, bilateral_d=9,
                    bilateral_sigma_color=75, bilateral_sigma_space=75,
                    palette_clusters=12, saturation_boost=1.35,
                    sharpen_sigma=1.2, sharpen_intensity=0.2):
    h, w = img.shape[:2]

    # Resize if too large
    if max(h, w) > max_dim:
        scale = max_dim / max(h, w)
        img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)

    # Convert to RGB
    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

    # Apply bilateral smoothing multiple times to preserve edges while removing noise
    smoothed = img_rgb.copy()
    for _ in range(3):
        smoothed = cv2.bilateralFilter(smoothed, bilateral_d, bilateral_sigma_color, bilateral_sigma_space)

    # Edge detection
    gray = cv2.cvtColor(smoothed, cv2.COLOR_RGB2GRAY)
    blurred = cv2.medianBlur(gray, ksize_blur)
    edges = cv2.Canny(blurred, 100, 200)
    edges = cv2.bitwise_not(edges)  # invert edges for masking

    # Color quantization using k-means (palette_clusters defines number of colors)
    Z = smoothed.reshape((-1, 3))
    Z = np.float32(Z)
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
    _, labels, centers = cv2.kmeans(Z, palette_clusters, None, criteria, 10, cv2.KMEANS_RANDOM_CENTERS)
    centers = np.uint8(centers)
    quantized = centers[labels.flatten()].reshape(smoothed.shape)

    # Merge quantized color with edges
    cartoon = cv2.bitwise_and(quantized, quantized, mask=edges)

    # Boost saturation
    hsv = cv2.cvtColor(cartoon, cv2.COLOR_RGB2HSV)
    hsv[:, :, 1] = np.clip(hsv[:, :, 1] * saturation_boost, 0, 255)
    cartoon = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)

    # Sharpen for a punchy effect
    blurred = cv2.GaussianBlur(cartoon, (0, 0), sharpen_sigma)
    cartoon = cv2.addWeighted(cartoon, 1 + sharpen_intensity, blurred, -sharpen_intensity, 0)

    # Return in BGR (for OpenCV compatibility)
    cartoon_bgr = cv2.cvtColor(cartoon, cv2.COLOR_RGB2BGR)
    return cartoon_bgr


def sketch_image(img):
    img_gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    img_blur = cv2.GaussianBlur(img_gray, (21, 21), 0)
    img_invert = cv2.bitwise_not(img_blur)

    def dodge(front, back):
        return cv2.divide(front, 255 - back, scale=256)

    sketch = dodge(img_gray, img_invert)
    sketch = cv2.normalize(sketch, None, 0, 255, cv2.NORM_MINMAX)
    return sketch


def pencil_color_image(img):
    cartoon = cartoonize_image(img)

    if cartoon.shape != img.shape:
        cartoon = cv2.resize(cartoon, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_AREA)

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (21, 21), 0)
    inverted_blur = 255 - blurred

    def dodge(front, back):
        return cv2.divide(front, 255 - back, scale=256)

    sketch = dodge(gray, inverted_blur)
    sketch_norm = cv2.normalize(sketch, None, 0, 255, cv2.NORM_MINMAX)
    sketch_colored = cv2.cvtColor(sketch_norm, cv2.COLOR_GRAY2BGR)

    if cartoon.shape != sketch_colored.shape:
        sketch_colored = cv2.resize(sketch_colored, (cartoon.shape[1], cartoon.shape[0]), interpolation=cv2.INTER_AREA)

    pencil = cv2.addWeighted(cartoon, 0.6, sketch_colored, 0.4, 0)

    hsv = cv2.cvtColor(pencil, cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[:, :, 1] = np.clip(hsv[:, :, 1] * 1.2, 0, 255)
    hsv[:, :, 2] = np.clip(hsv[:, :, 2] * 1.1, 0, 255)
    pencil = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)

    blurred_final = cv2.GaussianBlur(pencil, (0, 0), 1)
    pencil = cv2.addWeighted(pencil, 1.1, blurred_final, -0.1, 0)
    return pencil

def watercolor_style(img):
    # img: numpy ndarray (BGR, from OpenCV)
    image = img.copy()

    # Resize for speed if too big (optional, else remove)
    max_dim = 900
    h, w = image.shape[:2]
    if max(h, w) > max_dim:
        scale = max_dim / max(h, w)
        image = cv2.resize(image, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_CUBIC)

    # Remove Impurities
    image_cleared = image.copy()
    for _ in range(3):
        image_cleared = cv2.medianBlur(image_cleared, 3)
    image_cleared = cv2.edgePreservingFilter(image_cleared, flags=1, sigma_s=50, sigma_r=0.4)

    # Bilateral Filtering (soft then stronger)
    image_filtered = image_cleared.copy()
    for _ in range(2):
        image_filtered = cv2.bilateralFilter(image_filtered, d=5, sigmaColor=40, sigmaSpace=20)
    for _ in range(2):
        image_filtered = cv2.bilateralFilter(image_filtered, d=7, sigmaColor=60, sigmaSpace=30)

    # Sharpening
    gaussian_mask = cv2.GaussianBlur(image_filtered, (7, 7), 2)
    image_sharp = cv2.addWeighted(image_filtered, 1.5, gaussian_mask, -0.5, 0)
    image_sharp = cv2.addWeighted(image_sharp, 1.3, gaussian_mask, -0.3, 5)

    return image_sharp




# -----------------------
# ONNX helpers: preprocess, run, postprocess (robust)
# -----------------------
def make_valid_dim(x):
    # Ensure dimensions are at least 32 to avoid zero dims for very small images
    return max(32, int(x))


def preprocess_for_onnx_both(img):
    """
    Prepare two possible inputs:
    - nchw_tensor: (1, 3, H, W)
    - nhwc_tensor: (1, H, W, 3)
    Return both along with original size and the resized size returned to model.
    """
    h, w = img.shape[:2]
    # Force to multiple of 32 (required by many AnimeGAN variants)
    new_h = make_valid_dim((h // 32) * 32)
    new_w = make_valid_dim((w // 32) * 32)
    if new_h <= 0:
        new_h = 32
    if new_w <= 0:
        new_w = 32

    img_resized = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)
    img_rgb = cv2.cvtColor(img_resized, cv2.COLOR_BGR2RGB).astype(np.float32)

    # Normalize to [-1, 1]
    img_norm = (img_rgb / 127.5) - 1.0

    # NHWC (1, H, W, 3)
    nhwc = np.expand_dims(img_norm, axis=0).astype(np.float32)

    # NCHW (1, 3, H, W)
    nchw = np.expand_dims(np.transpose(img_norm, (2, 0, 1)), axis=0).astype(np.float32)

    return nchw, nhwc, (h, w), (new_h, new_w)


def postprocess_onnx_output(output):
    """
    Accept raw ONNX output (numpy array-like), handle shapes:
    - possible shapes: (1, 3, H, W), (3, H, W), (1, H, W, 3), (H, W, 3)
    Convert to HWC uint8 in BGR (OpenCV) order.
    Normalize is assumed to be [-1,1].
    """
    out = np.array(output)

    # Remove batch if present
    if out.ndim == 4 and out.shape[0] == 1:
        out = np.squeeze(out, axis=0)

    if out.ndim == 3:
        # If channels-first (3, H, W) -> transpose to H,W,3
        if out.shape[0] == 3:
            out = np.transpose(out, (1, 2, 0))
        # else assume it's already HWC (H, W, 3)
    else:
        raise RuntimeError(f"Unexpected ONNX output shape after squeeze: {out.shape}")

    # Denormalize to [0,255]
    try:
        out_img = ((out + 1.0) * 127.5).clip(0, 255).astype(np.uint8)
    except Exception:
        # if the model produces 0..255 already
        out_img = np.clip(out, 0, 255).astype(np.uint8)

    # Convert RGB->BGR for OpenCV saving/viewing
    if out_img.shape[2] == 3:
        out_img = cv2.cvtColor(out_img, cv2.COLOR_RGB2BGR)
    return out_img


def run_onnx_safe(nchw, nhwc):
    """
    Try running the session with the best guess. If the session declares layout, prefer that.
    Otherwise attempt nchw first then nhwc as fallback (or vice versa depending on detected info).
    """
    if session is None:
        raise RuntimeError("ONNX session not available")

    input_name = session.get_inputs()[0].name

    # If we detected layout at load time, use it first
    layout = model_input_info.get('detected_layout') if model_input_info else None

    # build two candidate feeds
    feeds = []
    if layout == 'NHWC':
        feeds = [(nhwc, 'NHWC'), (nchw, 'NCHW')]
    elif layout == 'NCHW':
        feeds = [(nchw, 'NCHW'), (nhwc, 'NHWC')]
    else:
        # unknown -> try NCHW first (most common) then NHWC
        feeds = [(nchw, 'NCHW'), (nhwc, 'NHWC')]

    last_exception = None
    for tensor, tag in feeds:
        try:
            out = session.run(None, {input_name: tensor})
            # success
            return out[0]  # return first output raw
        except Exception as e:
            # capture and continue to try other layout
            last_exception = e
            app.logger.debug(f"ONNX run failed for layout {tag}: {e}")
            continue

    # if we get here, both attempts failed
    raise last_exception if last_exception is not None else RuntimeError("ONNX inference failed for unknown reason")




def get_user_conversion_count(user_id):
    """Total conversions by user (all styles except AI styles)"""
    return GalleryImage.query.filter_by(user_id=user_id).count()

def get_user_ai_conversion_count(user_id):
    """AI mode conversion counter (assumes 'ai' in filename or a 'style' column in GalleryImage model; adapt as needed)"""
    # Option 1: If GalleryImage has a style column
    return GalleryImage.query.filter_by(user_id=user_id).filter(
        GalleryImage.filename.like('ai_%')  # Or use style="ai" if you track it
    ).count()
    # If using a `style` column: return GalleryImage.query.filter_by(user_id=user_id, style="ai").count()





# -----------------------
# Flask routes
# -----------------------
@app.route('/')
def home():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        address = request.form.get("address", "").strip()
        phone = request.form.get("phone", "").strip()

        # Validate required fields
        if not username or not email or not password:
            flash("All fields are required!", "danger")
            return redirect(url_for("register"))

        if User.query.filter_by(username=username).first():
            flash("Username already exists!", "danger")
            return redirect(url_for("register"))
        if User.query.filter_by(email=email).first():
            flash("Email already registered!", "danger")
            return redirect(url_for("register"))

        hashed = generate_password_hash(password, method='pbkdf2:sha256')
        new_user = User(username=username, email=email, password_hash=hashed, address=address, phone=phone)
        db.session.add(new_user)
        db.session.commit()
        flash("Registration successful! Please login.", "success")
        return redirect(url_for("home"))

    # GET request
    return render_template("register.html")


import base64
import io
import numpy as np
from PIL import Image
from flask import render_template, request, jsonify

# Optional: Only if you want MediaPipe processing (for a "mediapipe" style)
try:
    import mediapipe as mp
    mp_face = mp.solutions.face_mesh.FaceMesh(static_image_mode=True, max_num_faces=1)
except ImportError:
    mp = None
    mp_face = None


# app.py -- FULL SECTION for LIVE CAMERA CONVERSION

import base64
import io
import numpy as np
import cv2
from PIL import Image
from flask import render_template, request, jsonify

# ---------------------------------------
# (All your other imports and setup above)
# ---------------------------------------

# MediaPipe: Top-level import and initialization
try:
    import mediapipe as mp
    mp_face = mp.solutions.face_mesh.FaceMesh(static_image_mode=True, max_num_faces=1)
except ImportError:
    mp = None
    mp_face = None

# -----------------------------------
# Flask route to render camera page
# -----------------------------------
@app.route('/live_camera')
@login_required
def live_camera():
    return render_template('live_camera.html')

# -----------------------------------
# Flask route to process one captured frame (AJAX)
# -----------------------------------
@app.route('/live_convert', methods=['POST'])
@login_required
def live_convert():
    data = request.get_json()
    img_data = data['image']
    style = data['style']

    # Decode base64 PNG from JS
    img_str = img_data.split(",")[1]
    image_bytes = base64.b64decode(img_str)
    pil_img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    img_np = np.array(pil_img)[..., ::-1]  # RGB to BGR for OpenCV

    # ====== STYLE PROCESSING ======
    if style == 'cartoon':
        result = cartoonize_image(img_np)
    elif style == 'anime':
        nchw, nhwc, orig_size, _ = preprocess_for_onnx_both(img_np)
        out = run_onnx_safe(nchw, nhwc)
        result = postprocess_onnx_output(out)
        result = cv2.resize(result, (orig_size[1], orig_size[0]), interpolation=cv2.INTER_AREA)
    elif style == 'ghibli':
        result = ghibli_style(img_np)
    elif style == 'sketch':
        skt = sketch_image(img_np)
        result = cv2.cvtColor(skt, cv2.COLOR_GRAY2BGR)
    elif style == 'watercolor':
        result = watercolor_style(img_np)
    elif style == 'mediapipe' and mp_face is not None:
        results = mp_face.process(cv2.cvtColor(img_np, cv2.COLOR_BGR2RGB))
        result = img_np.copy()
        if results.multi_face_landmarks:
            for face_landmarks in results.multi_face_landmarks:
                for lm in face_landmarks.landmark:
                    h, w, _ = result.shape
                    cx, cy = int(lm.x * w), int(lm.y * h)
                    cv2.circle(result, (cx, cy), 1, (0, 255, 0), 1)
    else:  # fallback
        result = img_np

    # Encode to base64 PNG for browser
    _, buf = cv2.imencode('.png', result)
    image_b64 = base64.b64encode(buf.tobytes()).decode('utf-8')
    data_url = f"data:image/png;base64,{image_b64}"
    return jsonify({'image': data_url})

# -----------------------------------
# (Rest of your Flask app continues below)
# -----------------------------------

@app.route('/upload_live_image', methods=['POST'])
@login_required
def upload_live_image():
    data = request.get_json()
    img_data = data.get('image', '')
    if not img_data.startswith('data:image/png;base64,'):
        return jsonify({"error": "Invalid image data"}), 400
    
    b64str = img_data.split(',')[1]
    try:
        img_bytes = base64.b64decode(b64str)
    except Exception:
        return jsonify({"error": "Invalid base64"}), 400
    
    # Generate unique filename
    filename = f"live_{current_user.id}_{int(time.time())}.png"
    user_folder = os.path.join(app.root_path, "static", "gallery", current_user.username)
    os.makedirs(user_folder, exist_ok=True)
    filepath = os.path.join(user_folder, filename)
    
    # Save file physically
    with open(filepath, 'wb') as f:
        f.write(img_bytes)
    
    # Save to DB
    gallery_img = GalleryImage(user_id=current_user.id, filename=filename, image_data=img_bytes)
    db.session.add(gallery_img)
    db.session.commit()
    
    return jsonify({"status": "success"})

def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash("Admin access required.", "danger")
            return redirect(url_for("dashboard"))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/admin/feedbacks')
@login_required
@admin_required
def admin_feedbacks():
    # Pagination params
    page = request.args.get('page', 1, type=int)
    per_page = 10

    # Optional search parameter
    search = request.args.get('search', '', type=str).strip()

    # Base query
    query = Feedback.query.order_by(Feedback.timestamp.desc())

    # Search filter example on feedback text or username
    if search:
        query = query.join(Feedback.user).filter(
            db.or_(
                Feedback.feedback_text.ilike(f'%{search}%'),
                User.username.ilike(f'%{search}%')
            )
        )

    # Pagination
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    feedbacks = pagination.items

    return render_template(
        'admin_dashboard.html',
        feedbacks=feedbacks,
        pagination=pagination,
        search=search
    )
    
from flask import jsonify

@app.route('/admin/api/feedback/<int:fb_id>')
@login_required
@admin_required
def admin_feedback_detail(fb_id):
    fb = Feedback.query.get_or_404(fb_id)
    data = {
        'user': fb.user.username if fb.user else "Anonymous",
        'timestamp': fb.timestamp.strftime("%Y-%m-%d %H:%M"),
        'rating': fb.rating,
        'q1': fb.q1,
        'q2': fb.q2,
        'q3': fb.q3,
        'q4': fb.q4,
        'q5': fb.q5,
        'q6': fb.q6,
        'q7': fb.q7,
        'q8': fb.q8,
        'q9': fb.q9,
        'feedback_text': fb.feedback_text,
    }
    return jsonify(data)
from flask_login import current_user
from functools import wraps
from flask import flash, redirect, url_for

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not getattr(current_user, 'is_admin', False):
            flash("Admin access required.", "danger")
            return redirect(url_for("dashboard"))
        return f(*args, **kwargs)
    return decorated_function


@app.route('/login', methods=['POST'])
def login():
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    user = User.query.filter_by(username=username).first()
    if user and user.verify_password(password):
        login_user(user)
        next_page = request.args.get('next')
        return redirect(next_page or url_for('dashboard'))
    flash('Invalid username or password', 'danger')
    return redirect(url_for('home'))




@app.route('/dashboard')
@login_required
def dashboard():
    print("DEBUG → username:", repr(current_user.username))  # check value
    initials = get_initials(current_user.username)
    print("DEBUG → initials:", initials)  # check output

    ai_available = (session is not None)
    FREE_GENERAL_LIMIT = 15
    converted_count = GalleryImage.query.filter_by(user_id=current_user.id).count()
    images_left = max(FREE_GENERAL_LIMIT - converted_count, 0)

    return render_template(
        "dashboard.html",
        username=current_user.username,
        initials=initials,
        email=current_user.email,
        address=current_user.address or "",
        ai_available=ai_available,
        images_left=images_left
    )

    
    
@app.route('/aimode')
@login_required
def aimode():
    ai_styles = [
        {"value": "ghibli_ai", "label": "AI Ghibli", "special": False},

        {"value": "anime_ayonix", "label": "AI Anime", "special": False},
    ]
    initials = get_initials(current_user.username)
    return render_template(
        "aimode.html",
        username=current_user.username,
        initials=initials,
        ai_styles=ai_styles,
    )




@app.route('/special/<style>')
@login_required
def special_page(style):
    if style not in ['ghibli', 'cartoon']:
        flash("Page not found", "danger")
        return redirect(url_for('aimode'))
    return render_template('special.html', style=style)  # show your blank or placeholder page

def add_watermark_bgr(image, text="SLSD", font_scale=1.5, thickness=2, opacity=0.58, margin=40):
    overlay = image.copy()
    h, w = image.shape[:2]
    font = cv2.FONT_HERSHEY_SIMPLEX
    text_size, _ = cv2.getTextSize(text, font, font_scale, thickness)
    text_width, text_height = text_size
    x = w - text_width - margin
    y = h - margin
    cv2.putText(overlay, text, (x, y), font, font_scale, (255, 255, 255), thickness, cv2.LINE_AA)
    watermarked = cv2.addWeighted(overlay, opacity, image, 1 - opacity, 0)
    return watermarked




@app.route('/profile')
@login_required
def profile():
    initials = get_initials(current_user.username)
    total_images = GalleryImage.query.filter_by(user_id=current_user.id).count()
    recent_images = GalleryImage.query.filter_by(user_id=current_user.id).order_by(GalleryImage.uploaded_at.desc()).limit(6).all()
    return render_template("profile.html",
                           username=current_user.username,
                           email=current_user.email,
                           address=current_user.address or "No address provided",
                           phone=current_user.phone or "Not Provided",
                           initials=initials,
                           total_images=total_images,
                           recent_images=recent_images,
                           member_since=current_user.created_at.strftime("%b %Y") if current_user.created_at else "Joining")


@app.route('/settings', methods=['GET', 'POST'])
@login_required
def settings():
    if request.method == "POST":
        new_username = request.form.get("username", current_user.username).strip()
        new_email = request.form.get("email", current_user.email).strip()
        new_address = request.form.get("address", current_user.address or "").strip()
        new_phone = request.form.get("phone", current_user.phone or "").strip()
        new_password = request.form.get("password", "").strip()

        # Prevent duplicate usernames/emails
        if new_username != current_user.username and User.query.filter_by(username=new_username).first():
            flash("Username already taken!", "danger")
            return redirect(url_for("settings"))
        if new_email != current_user.email and User.query.filter_by(email=new_email).first():
            flash("Email already registered!", "danger")
            return redirect(url_for("settings"))

        # Update fields
        current_user.username = new_username
        current_user.email = new_email
        current_user.address = new_address
        current_user.phone = new_phone

        if new_password:
            current_user.password = generate_password_hash(new_password, method="pbkdf2:sha256")

        db.session.commit()
        flash("Profile updated successfully!", "success")
        return redirect(url_for("profile"))

    initials = get_initials(current_user.username)
    return render_template("settings.html",
                           username=current_user.username,
                           email=current_user.email,
                           address=current_user.address or "",
                           phone=current_user.phone or "",
                           initials=initials)

    


@app.route('/process_image', methods=['POST'])
@login_required
def process_image():
    style = request.form.get("style")  # Must get style before gating logic

    # Limits:
    FREE_GENERAL_LIMIT = 15
    FREE_AI_LIMIT = 10
    AI_STYLES = ["ghibli_ai", "anime_ayonix"]  # Add all your AI styles here

    # Gate AI usage
    if style in AI_STYLES:
        ai_conversions = GalleryImage.query.filter(
            GalleryImage.user_id == current_user.id,
            GalleryImage.filename.like('ai_%')  # assuming AI images prefixed with ai_
        ).count()

        if ai_conversions >= FREE_AI_LIMIT:
            flash("Free AI conversion limit exceeded. Please subscribe for more.", "warning")
            return redirect(url_for("pricing"))

    else:
        # Gate general (non-AI) usage
        total_conversions = GalleryImage.query.filter(
            GalleryImage.user_id == current_user.id
        ).count()

        if total_conversions >= FREE_GENERAL_LIMIT:
            flash("Free conversion limit exceeded. Please subscribe to continue.", "warning")
            return redirect(url_for("pricing"))

    # Validate image file presence
    if 'image' not in request.files or request.files['image'].filename.strip() == "":
        flash("No image provided", "danger")
        return redirect(url_for("aimode"))
    file = request.files.get("image")
    if not file:
        flash("No file uploaded", "danger")
        return redirect(url_for("aimode"))
    image_bytes = file.read()
    if not image_bytes:
        flash("Empty image uploaded", "danger")
        return redirect(url_for("aimode"))

    # Load image as numpy array (BGR)
    img = load_image_from_bytes(image_bytes)

    output_bytes = None
    filename = None

    try:
        if style == "ghibli_ai":
            from ghibli_converter import ai_ghibli
            input_pil = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
            output_pil = ai_ghibli(input_pil)
            buf = io.BytesIO()
            output_pil.save(buf, format="JPEG")
            output_bytes = buf.getvalue()
            filename = f"ai_ghibli_{int(time.time())}.jpg"  # AI prefix
        elif style == "ghibli":
            output_img = ghibli_style(img)
            output_img = add_watermark_bgr(output_img)
            success, buf = cv2.imencode(".jpg", output_img)
            if not success:
                raise RuntimeError("Classical Ghibli processing failed")
            output_bytes = buf.tobytes()
            filename = f"classical_ghibli_{int(time.time())}.jpg"
        elif style == "cartoon":
            output_img = cartoonize_image(img)
            output_img = add_watermark_bgr(output_img)
            success, buf = cv2.imencode(".jpg", output_img)
            if not success:
                raise RuntimeError("Cartoon style processing failed")
            output_bytes = buf.tobytes()
            filename = f"cartoon_{int(time.time())}.jpg"
        elif style == "sketch":
            skt = sketch_image(img)
            output_img = cv2.cvtColor(skt, cv2.COLOR_GRAY2BGR)
            output_img = add_watermark_bgr(output_img)
            success, buf = cv2.imencode(".jpg", output_img)
            if not success:
                raise RuntimeError("Sketch style processing failed")
            output_bytes = buf.tobytes()
            filename = f"sketch_{int(time.time())}.jpg"
        elif style == "pencil":
            output_img = pencil_color_image(img)
            output_img = add_watermark_bgr(output_img)
            success, buf = cv2.imencode(".jpg", output_img)
            if not success:
                raise RuntimeError("Pencil style processing failed")
            output_bytes = buf.tobytes()
            filename = f"pencil_{int(time.time())}.jpg"
        elif style == "watercolor":
            output_img = watercolor_style(img)
            output_img = add_watermark_bgr(output_img)
            success, buf = cv2.imencode('.jpg', output_img)
            if not success:
                raise RuntimeError("Watercolor style processing failed")
            output_bytes = buf.tobytes()
            filename = f"watercolor_{int(time.time())}.jpg"
        elif style == "anime_ayonix":
            if session is None:
                flash("Anime model unavailable", "danger")
                return redirect(url_for("aimode"))
            nchw, nhwc, orig_size, _ = preprocess_for_onnx_both(img)
            out = run_onnx_safe(nchw, nhwc, session, model_input_info, app)
            output_img = postprocess_onnx_output(out)
            output_img = cv2.resize(output_img, (orig_size[1], orig_size[0]), interpolation=cv2.INTER_AREA)
            output_img = add_watermark_bgr(output_img)
            success, buf = cv2.imencode(".jpg", output_img)
            if not success:
                raise RuntimeError("Anime style processing failed")
            output_bytes = buf.tobytes()
            filename = f"ai_anime_{int(time.time())}.jpg"
        else:
            flash("Invalid style selected", "danger")
            return redirect(url_for("aimode"))

    except Exception as e:
        flash(str(e), "danger")
        return redirect(url_for("aimode"))

    if output_bytes is None or filename is None:
        flash("Image processing failed", "danger")
        return redirect(url_for("aimode"))

    user_folder = os.path.join(app.root_path, "static", "gallery", current_user.username)
    os.makedirs(user_folder, exist_ok=True)
    filepath = os.path.join(user_folder, filename)

    try:
        with open(filepath, "wb") as f:
            f.write(output_bytes)
    except Exception as e:
        flash("Failed to save processed image", "danger")
        return redirect(url_for("aimode"))

    try:
        gallery_img = GalleryImage(user_id=current_user.id, filename=filename, image_data=output_bytes)
        db.session.add(gallery_img)
        db.session.commit()
    except Exception as e:
        flash("Failed to save image metadata", "danger")
        return redirect(url_for("aimode"))

    data_uri = f"data:image/jpeg;base64,{base64.b64encode(output_bytes).decode()}"
    return render_template("result.html", image_data_uri=data_uri, style=style, download_filename=filename)


from flask import request, jsonify

RAZORPAY_KEY_ID = "rzp_test_RHs4jRnfWnXevM"
RAZORPAY_KEY_SECRET = "pXsWILv1XObtCAE5OO0sjKqQ"

razorpay_client = razorpay.Client(
    auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET)
)

import razorpay

client = razorpay.Client(auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET))

@app.route('/create_order', methods=['POST'])
@login_required
def create_order():
    data = request.json
    amount = data.get('amount')
    plan = data.get('plan')
    try:
        order = client.order.create({
            'amount': amount,
            'currency': 'INR',
            'payment_capture': 1,
            'notes': {'plan': plan, 'user_id': current_user.id}
        })
        return jsonify({'order_id': order['id'], 'amount': order['amount'], 'currency': order['currency']})
    except Exception as e:
        return jsonify({'error': str(e)}), 500



import hmac
import hashlib

@app.route('/verify_payment', methods=['POST'])
@login_required
def verify_payment():
    data = request.get_json()
    order_id = data.get('razorpay_order_id')
    payment_id = data.get('razorpay_payment_id')
    signature = data.get('razorpay_signature')
    plan = data.get('plan')

    # Verify signature
    generated_signature = hmac.new(
        b'your_razorpay_key_secret',
        msg=f"{order_id}|{payment_id}".encode(),
        digestmod=hashlib.sha256
    ).hexdigest()

    if generated_signature != signature:
        return jsonify({'success': False, 'message': 'Invalid signature'}), 400

    # Activate subscription for user here:
    # Save payment as successful in DB and update user subscription status

    # Example: creating/updating Subscription in DB with plan, start_date, expiry, etc.

    return jsonify({'success': True})

@app.route('/admin/update_prices', methods=['POST'])
@login_required
def update_art_prices():
    # Your logic to update pricing from form
    # ...
    flash("Prices updated successfully!", "success")
    return redirect(url_for('admin_dashboard'))






@app.route('/feedback', methods=['GET', 'POST'])
def feedback():
    if request.method == 'POST':
        # Defensive: Get form values safely
        q1 = request.form.get('q1', '')
        q2 = request.form.get('q2', '')
        q3 = request.form.get('q3', '')
        q4 = request.form.get('q4', '')
        q5 = request.form.get('q5', '')
        q6 = request.form.get('q6', '')
        q7 = request.form.get('q7', '')
        q8 = request.form.get('q8', '')
        q9 = request.form.get('q9', '')
        feedback_text = request.form.get('feedback_text', '').strip()
        rating = request.form.get('rating')
        
        try:
            rating = int(rating) if rating else None
        except ValueError:
            rating = None

        # Save feedback to database
        new_feedback = Feedback(
            user_id=getattr(current_user, 'id', None),
            q1=q1,
            q2=q2,
            q3=q3,
            q4=q4,
            q5=q5,
            q6=q6,
            q7=q7,
            q8=q8,
            q9=q9,
            feedback_text=feedback_text,
            rating=rating
        )

        try:
            db.session.add(new_feedback)
            db.session.commit()
            flash("Thank you for your valuable feedback!", "success")
        except Exception as e:
            db.session.rollback()
            flash("There was an error saving your feedback. Please try again.", "danger")
            # Optional: log the error

        # Redirect back to dashboard or wherever desired
        return redirect(url_for('dashboard'))

    # For GET requests, simply render the feedback page if separate
    return render_template('feedback.html')

@app.route('/gallery')
@login_required
def gallery():
    images = GalleryImage.query.filter_by(user_id=current_user.id).order_by(GalleryImage.uploaded_at.desc()).all()
    return render_template("gallery.html", images=images)


@app.route('/delete_image/<int:image_id>', methods=["POST"])
@login_required
def delete_image(image_id):
    img = GalleryImage.query.filter_by(id=image_id, user_id=current_user.id).first()
    if not img:
        flash("Image not found or unauthorized.", "danger")
        return redirect(url_for("gallery"))
    filepath = os.path.join(app.root_path, "static", "gallery", current_user.username, img.filename)
    if os.path.exists(filepath):
        os.remove(filepath)
    db.session.delete(img)
    db.session.commit()
    flash("Image deleted successfully.", "success")
    return redirect(url_for("gallery"))

RAZORPAY_KEY_ID = "rzp_test_RHs4jRnfWnXevM"        # Public key
RAZORPAY_KEY_SECRET = "pXsWILv1XObtCAE5OO0sjKqQ"  # Secret key - NEVER exposed to frontend

@app.route("/pricing")
@login_required
def pricing():
    plans = [
        {"title": "Starter Pack", "price": "₹600", "details": "1 Month access",
         "features": ["High quality processing", "Basic styles", "Email support"], "highlight": False},
        {"title": "Standard Pack", "price": "₹1500", "details": "3 Months access",
         "features": ["Includes AI-powered styles", "Priority queue", "Download history", "Premium support"],
         "highlight": True},
        {"title": "Unlimited Pack", "price": "₹8999", "details": "Unlimited conversions",
         "features": ["All features", "Fast processing", "Exclusive new styles", "Personalized requests"],
         "highlight": False},
    ]
    return render_template("pricing.html", plans=plans, razorpay_key=RAZORPAY_KEY_ID)



@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("home"))


# -----------------------
# Run
# -----------------------
if __name__ == "__main__":
    with app.app_context():
        db.create_all()
        admin_username = 'slsdsriram'
        admin_email = 'slsdsriram@gmail.com'
        admin_password = 'sriramsriram'  # Use a strong password!

        existing = Admin.query.filter_by(username=admin_username).first()
        if not existing:
            admin = Admin(
                username=admin_username,
                email=admin_email,
                password=generate_password_hash(admin_password)
            )
            db.session.add(admin)
            db.session.commit()
            print("Admin user created")
        else:
            print("Admin user already exists")

        if session is None:
            app.logger.info("ONNX session not available. AI style disabled")
        else:
            app.logger.info(f"ONNX session ready: {model_input_info}")

    app.run(debug=True)

