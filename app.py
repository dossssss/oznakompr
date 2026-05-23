from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.utils import secure_filename
import os
import time

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///oznakom.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = 'ключ'
UPLOAD_FOLDER = 'static/img'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER


db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login' 


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class infos(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(300), nullable=False)
    description = db.Column(db.Text)
    date = db.Column(db.String(50), nullable=False)
    place = db.Column(db.String(300), nullable=False)
    number = db.Column(db.Integer)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id')) 
    img = db.Column(db.String(300), default='default.jpg')
    is_public = db.Column(db.Boolean, default=False)


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


with app.app_context():
    db.create_all()


@app.route("/glav")
@app.route("/")
def glav():
    if current_user.is_authenticated:
        meetings = infos.query.filter_by(user_id=current_user.id).all()
    else:
        meetings = []
    return render_template("glav.html", meetings=meetings, user=current_user)

@app.route("/register", methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        
        existing_user = User.query.filter_by(username=username).first()
        if existing_user:
            flash("Имя пользователя уже занято!", "danger")
            return redirect('/register')
        
        existing_email = User.query.filter_by(email=email).first()
        if existing_email:
            flash("Email уже зарегистрирован!", "danger")
            return redirect('/register')
        
        new_user = User(username=username, email=email)
        new_user.set_password(password)
        
        try:
            db.session.add(new_user)
            db.session.commit()
            flash("Регистрация успешна! Теперь войдите.", "success")
            return redirect('/login')
        except:
            flash("Ошибка при регистрации!", "danger")
            return redirect('/register')
    
    return render_template("reg.html")

@app.route("/login", methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user)
            flash(f"Добро пожаловать, {username}!", "success")
            return redirect('/')
        else:
            flash("Неверное имя пользователя или пароль!", "danger")
    
    return render_template("log.html")

@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Вы вышли из системы", "info")
    return redirect('/')

@app.route("/create", methods=['POST', 'GET'])
@login_required 
def create():
    
    if not current_user.is_authenticated:
        flash("Войдите или зарегистрируйтесь, чтобы создать мероприятие", "warning")
        return redirect('/login')
    if current_user.is_authenticated:
        if request.method == 'POST':
            title = request.form['title']
            if not title:
                return "Заголовок не может быть пустым!"
            description = request.form['description']
            date = request.form['date']
            if not date:
                return "Необходимо назначить дату и время!"
            place = request.form['place']
            number = request.form['number']
            is_public = 'is_public' in request.form
            image_file = request.files.get('img')
            image_filename = 'default.jpg'
            if image_file and allowed_file(image_file.filename):
                filename = secure_filename(image_file.filename)
                image_filename = f"{current_user.id}_{int(time.time())}_{filename}"
                image_file.save(os.path.join(app.config['UPLOAD_FOLDER'], image_filename))
                image_filename = f"{current_user.id}_{int(time.time())}_{filename}"

            meeting = infos(
                title=title, 
                description=description, 
                date=date, 
                place=place, 
                number=number,
                user_id=current_user.id ,
                img=image_filename,
                is_public=is_public
                
            )
            
            try:
                db.session.add(meeting)
                db.session.commit()
                return redirect('/')
            except:
                return 'Произошла ошибка!'
        else:
            return render_template("create.html")
    else:
        return redirect('/glav')


@app.route("/event/<int:id>")
def event_public(id):
    meeting = infos.query.get_or_404(id)
    if not meeting.is_public:
        if not current_user.is_authenticated or current_user.id != meeting.user_id:
            flash("Доступ закрыт", "danger")
            return redirect('/')
    return render_template("event_public.html", meeting=meeting)


@app.route("/explore")
def explore():
    public_meetings = infos.query.filter_by(is_public=True).all()
    return render_template("explore.html", meetings=public_meetings)

@app.route("/edit/<int:id>", methods=['GET', 'POST'])
@login_required
def edit(id):
    meeting = infos.query.get_or_404(id)
    

    if meeting.user_id != current_user.id:
        flash("Доступ запрещён!", "danger")
        return redirect('/')
    
    if request.method == 'POST':
        meeting.title = request.form['title']
        meeting.description = request.form['description']
        meeting.date = request.form['date']
        meeting.place = request.form['place']
        meeting.number = request.form['number']
        meeting.is_public = 'is_public' in request.form
        try:
            db.session.commit()
            return redirect('/')
        except:
            return "Ошибка при редактировании!"
    else:
        return render_template("edit.html", meeting=meeting)


@app.route("/delete/<int:id>", methods=['POST'])
@login_required
def delete(id):
    meeting = infos.query.get_or_404(id)
    
    
    if meeting.user_id != current_user.id:
        flash("Доступ запрещён!", "danger")
        return redirect('/')
    
    try:
        db.session.delete(meeting)
        db.session.commit()
        return redirect('/')
    except:
        return "Ошибка при удалении!"



@app.route("/about")
def about():
    return render_template("about.html")


if __name__ == "__main__":
    app.run(debug=True)