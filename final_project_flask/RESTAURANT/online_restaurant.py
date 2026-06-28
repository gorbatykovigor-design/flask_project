from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_login import login_required, current_user, login_user, logout_user, LoginManager
from online_restaurant_db import Session, Menu, Orders, Reservation, Users
from datetime import datetime
import uuid
import os
from online_restaurant_db import Users

app = Flask(__name__)
app.secret_key = "your_secret_key"


login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

@login_manager.user_loader
def load_user(user_id):
    session_db = Session()
    user = session_db.get(Users, int(user_id))
    session_db.close()
    return user


@app.before_request
def create_csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = str(uuid.uuid4())


@app.route("/home")
def home():
    return render_template("home.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        nickname = request.form["nickname"]
        email = request.form["email"]
        password = request.form["password"]

        with Session() as cursor:
            user = cursor.query(Users).filter_by(nickname=nickname).first()

            if user:
                flash("Такий користувач вже існує")
                return redirect(url_for("register"))

            new_user = Users(
                nickname=nickname,
                email=email
            )
            new_user.set_password(password)

            cursor.add(new_user)
            cursor.commit()

        flash("Реєстрація успішна")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        nickname = request.form["nickname"]
        password = request.form["password"]

        with Session() as cursor:
            user = cursor.query(Users).filter_by(nickname=nickname).first()

            print(user)
            if user:
                print(user.nickname)
                print(user.check_password(password))

            if user and user.check_password(password):
                login_user(user)
                print("LOGIN OK")
                return redirect(url_for("home"))

        flash("Невірний логін або пароль")

    return render_template("login.html")

@app.route("/add_position", methods=["GET", "POST"])
def add_position():
    if not current_user.is_authenticated:
        return redirect(url_for("login"))

    if current_user.nickname != "Admin":
        return redirect(url_for("home"))

    if request.method == "POST":

        if request.form.get("csrf_token") != session["csrf_token"]:
            return "Запит заблоковано!", 403

        name = request.form["name"]
        file = request.files.get("img")
        ingredients = request.form["ingredients"]
        description = request.form["description"]
        price = request.form["price"]
        weight = request.form["weight"]

        if not file or not file.filename:
            return "Файл не вибрано або завантаження не вдалося"

        unique_filename = f"{uuid.uuid4()}_{file.filename}"
        BASE_DIR = os.path.dirname(os.path.abspath(__file__))
        output_path = os.path.join(BASE_DIR, "static", "menu", unique_filename)

        with open(output_path, "wb") as f:
            f.write(file.read())

        with Session() as cursor:
            new_position = Menu(
                name=name,
                ingredients=ingredients,
                description=description,
                price=price,
                weight=weight,
                file_name=unique_filename
            )
            cursor.add(new_position)
            cursor.commit()

        flash("Позицію додано успішно!")

    return render_template(
        "add_position.html",
        csrf_token=session["csrf_token"]
    )


@app.route("/menu")
def menu():
    with Session() as cursor:
        all_positions = cursor.query(Menu).filter_by(active=True).all()

    return render_template(
        "menu.html",
        all_positions=all_positions
    )


@app.route("/position/<name>", methods=["GET", "POST"])
def position(name):

    if request.method == "POST":

        if request.form.get("csrf_token") != session["csrf_token"]:
            return "Запит заблоковано!", 403

        position_name = request.form.get("name")
        position_num = request.form.get("num")

        if "basket" not in session:
            basket = {}
            basket[position_name] = position_num
            session["basket"] = basket
        else:
            basket = session.get("basket")
            basket[position_name] = position_num
            session["basket"] = basket

        flash("Позицію додано у кошик!")

    with Session() as cursor:
        us_position = cursor.query(Menu).filter_by(
            active=True,
            name=name
        ).first()

    return render_template(
        "position.html",
        csrf_token=session["csrf_token"],
        position=us_position
    )


@app.route("/test_basket")
def test_basket():
    basket = session.get("basket", {})
    return basket


@app.route("/create_order", methods=["GET", "POST"])
def create_order():

    basket = session.get("basket")

    if request.method == "POST":

        if request.form.get("csrf_token") != session["csrf_token"]:
            return "Запит заблоковано!", 403

        if not current_user.is_authenticated:
            flash("Для оформлення замовлення необхідно бути зареєстрованим")

        else:
            if not basket:
                flash("Ваш кошик порожній")

            else:
                with Session() as cursor:

                    new_order = Orders(
                        order_list=basket,
                        order_time=datetime.now(),
                        user_id=current_user.id
                    )

                    cursor.add(new_order)
                    cursor.commit()

                    session.pop("basket", None)

                    cursor.refresh(new_order)

                    return redirect(f"/my_order/{new_order.id}")

    return render_template(
        "create_order.html",
        csrf_token=session["csrf_token"],
        basket=basket
    )


@app.route('/my_order')
@login_required
def my_orders():
    with Session() as cursor:
        us_orders = cursor.query(Orders).filter_by(user_id=current_user.id).all()
    return render_template('my_orders.html', us_orders=us_orders)






@app.route("/my_order/<int:id>")
@login_required
def my_order(id):
    with Session() as cursor:
        us_order = cursor.query(Orders).filter_by(id=id).first()
        total_price = sum(int(cursor.query(Menu).filter_by(name=i).first().price) * int(cnt) for i, cnt in us_order.order_list.items())
    return render_template('my_order.html', order=us_order, total_price=total_price)





@app.route('/reserved', methods=['GET', 'POST'])
@login_required
def reserved():
    if request.method == "POST":
        if request.form.get("csrf_token") != session["csrf_token"]:
            return "Запит заблоковано!", 403


        table_type = request.form['table_type']
        reserved_time_start = request.form['time']



        with Session() as cursor:
            reserved_check = cursor.query(Reservation).filter_by(type_table=table_type).count()
            user_reserved_check = cursor.query(Reservation).filter_by(user_id=current_user.id).first()


            message = f'Бронь на {reserved_time_start} столика на {table_type} людини успішно створено!'
            if reserved_check < 5:
                new_reserved = Reservation(type_table=table_type, time_start=reserved_time_start, user_id=current_user.id)
                cursor.add(new_reserved)
                cursor.commit()
            elif user_reserved_check:
                message = 'Можна мати лише одну активну бронь'
            else:
                message = 'На жаль, бронь такого типу стола наразі неможлива'
            return render_template('reserved.html', message=message, csrf_token=session["csrf_token"])
    return render_template('reserved.html', csrf_token=session["csrf_token"])





@app.route('/reservations_check', methods=['GET', 'POST'])
@login_required
def reservations_check():
    if current_user.nickname != 'Admin':
        return redirect(url_for('home'))


    if request.method == "POST":
        if request.form.get("csrf_token") != session["csrf_token"]:
            return "Запит заблоковано!", 403


        reserv_id = request.form['reserv_id']
        with Session() as cursor:
            reservation = cursor.query(Reservation).filter_by(id=reserv_id).first()
            cursor.delete(reservation)
            cursor.commit()


    with Session() as cursor:
        all_reservations = cursor.query(Reservation).all()
        return render_template('reservations_check.html', all_reservations=all_reservations, csrf_token=session["csrf_token"])





@app.route('/menu_check', methods=['GET', 'POST'])
@login_required
def menu_check():
    if current_user.nickname != 'Admin':
        return redirect(url_for('home'))

    if request.method == 'POST':
        if request.form.get("csrf_token") != session['csrf_token']:
            return "Запит заблоковано!", 403

        position_id = request.form['pos_id']
        with Session() as cursor:
            position_obj = cursor.query(Menu).filter_by(id=position_id).first()
            if 'change_status' in request.form:
                position_obj.active = not position_obj.active
            elif 'delete_position' in request.form:
                cursor.delete(position_obj)
            cursor.commit()

    with Session() as cursor:
        all_positions = cursor.query(Menu).all()
    return render_template('check_menu.html', all_positions=all_positions, csrf_token=session["csrf_token"])



@app.route('/all_users')
@login_required
def all_users():
    if current_user.nickname != 'Admin':
        return redirect(url_for('home'))

    with Session() as cursor:
        all_users = cursor.query(Users).with_entities(Users.id, Users.nickname, Users.email).all()
    return render_template('all_users.html', all_users=all_users)





if __name__ == "__main__":
    app.run(debug=True)