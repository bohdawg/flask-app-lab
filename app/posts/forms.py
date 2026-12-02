from datetime import datetime
from flask_wtf import FlaskForm
from wtforms import (StringField, TextAreaField, BooleanField, DateTimeLocalField,
                     SelectField, SelectMultipleField, SubmitField)
from wtforms.validators import DataRequired, Length
from app import db
from app.models import User
from .models import Tag

CATEGORIES = [
    ("news", "Новини"),
    ("publication", "Публікація"),
    ("tech", "Технології"),
    ("other", "Інше"),
]


class PostForm(FlaskForm):
    title = StringField(
        "Заголовок",
        validators=[
            DataRequired(message="Вкажіть заголовок"),
            Length(min=2, max=150, message="Заголовок має містити від 2 до 150 символів")
        ]
    )
    content = TextAreaField(
        "Текст",
        render_kw={"rows": 5, "cols": 40},
        validators=[DataRequired(message="Введіть текст поста")]
    )
    is_active = BooleanField("Активний пост", default=True)
    publish_date = DateTimeLocalField(
        "Дата публікації",
        format="%Y-%m-%dT%H:%M",
        default=datetime.now,
        validators=[DataRequired(message="Вкажіть дату публікації")]
    )
    category = SelectField(
        "Категорія",
        choices=CATEGORIES,
        validators=[DataRequired(message="Оберіть категорію")]
    )
    author_id = SelectField("Автор", coerce=int)
    tags = SelectMultipleField("Теги", coerce=int)
    submit = SubmitField("Зберегти")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        users = db.session.scalars(db.select(User).order_by(User.id)).all()
        self.author_id.choices = [(u.id, u.username) for u in users]
        tags = db.session.scalars(db.select(Tag).order_by(Tag.name)).all()
        self.tags.choices = [(t.id, t.name) for t in tags]
