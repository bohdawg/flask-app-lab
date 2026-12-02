import unittest
from datetime import datetime
from app import create_app, db
from app.models import User
from app.posts.models import Post, Tag

PREFIX = "/post"

VALID_DATA = {
    "title": "My first post",
    "content": "This is TDD!",
    "is_active": "y",
    "publish_date": "2026-11-24T12:00",
    "category": "tech",
    "author_id": "1",
}

class PostTestCase(unittest.TestCase):

    def setUp(self):
        """Тестовий застосунок і чиста in-memory БД перед кожним тестом."""
        self.app = create_app("testing")
        self.client = self.app.test_client()
        with self.app.app_context():
            db.create_all()
            db.session.add_all([
                User(username="user1", email="user1@ex.com", password="1234"),
                User(username="user2", email="user2@ex.com", password="1234"),
                Tag(name="Tech"),
                Tag(name="Art"),
            ])
            db.session.commit()

    def tearDown(self):
        """Очищення бази після кожного тесту."""
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    def create_post(self, **overrides):
        """Допоміжний метод: створює пост напряму в БД, повертає його id."""
        data = {
            "title": "Test post",
            "content": "Test content",
            "category": "tech",
            "posted": datetime(2026, 11, 24, 12, 0),
            **overrides,
        }
        with self.app.app_context():
            post = Post(**data)
            db.session.add(post)
            db.session.commit()
            return post.id

    def get_posts(self):
        """Допоміжний метод: усі пости з БД."""
        with self.app.app_context():
            return db.session.scalars(db.select(Post)).all()

    def get_post_tags(self, post_id):
        """Допоміжний метод: назви тегів поста."""
        with self.app.app_context():
            post = db.session.get(Post, post_id)
            return sorted(tag.name for tag in post.tags)

    def add_tag_to_post(self, post_id, tag_id):
        """Допоміжний метод: додає тег до поста."""
        with self.app.app_context():
            post = db.session.get(Post, post_id)
            post.tags.append(db.session.get(Tag, tag_id))
            db.session.commit()

    # --- US01: створення поста ---
    def test_create_post_page(self):
        """GET /post/create: є форма з полями."""
        response = self.client.get(f"{PREFIX}/create")
        self.assertEqual(response.status_code, 200)
        for field in ("title", "content", "is_active", "publish_date", "category", "author_id", "tags"):
            self.assertIn(f'name="{field}"'.encode(), response.data)

    def test_create_post(self):
        """POST /post/create: пост збережено, redirect, flash."""
        response = self.client.post(f"{PREFIX}/create", data=VALID_DATA, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("успішно додано".encode(), response.data)

        posts = self.get_posts()
        self.assertEqual(len(posts), 1)
        self.assertEqual(posts[0].title, "My first post")
        self.assertEqual(posts[0].content, "This is TDD!")
        self.assertEqual(posts[0].category, "tech")
        self.assertTrue(posts[0].is_active)
        self.assertEqual(posts[0].posted, datetime(2026, 11, 24, 12, 0))
        self.assertEqual(posts[0].user_id, 1)
        self.assertEqual(self.get_post_tags(posts[0].id), [])

    def test_create_post_redirect(self):
        """Після створення - redirect на список (PRG)."""
        response = self.client.post(f"{PREFIX}/create", data=VALID_DATA)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith(PREFIX))

    def test_create_post_with_author_and_tags(self):
        """Автор і теги з форми зберігаються в БД."""
        data = {**VALID_DATA, "author_id": "2", "tags": ["1", "2"]}
        self.client.post(f"{PREFIX}/create", data=data)
        post = self.get_posts()[0]
        self.assertEqual(post.user_id, 2)
        self.assertEqual(self.get_post_tags(post.id), ["Art", "Tech"])

    def test_create_post_unknown_author(self):
        """Автор поза списком: помилка, пост не збережено."""
        response = self.client.post(f"{PREFIX}/create", data={**VALID_DATA, "author_id": "99"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.get_posts(), [])

    def test_create_post_invalid(self):
        """Занадто короткий заголовок: помилка, пост не збережено."""
        response = self.client.post(f"{PREFIX}/create", data={**VALID_DATA, "title": "a"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("від 2 до 150".encode(), response.data)
        self.assertIn("Перевірте правильність".encode(), response.data)
        self.assertEqual(self.get_posts(), [])

    def test_create_post_wrong_category(self):
        """Категорія поза списком: помилка, пост не збережено."""
        response = self.client.post(f"{PREFIX}/create", data={**VALID_DATA, "category": "unknown"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.get_posts(), [])

    # --- US02: список постів ---
    def test_list_posts(self):
        """GET /post: видно пости, новіші - першими."""
        self.create_post(title="Older post", posted=datetime(2026, 11, 1, 10, 0))
        self.create_post(title="Newer post", posted=datetime(2026, 11, 20, 10, 0))
        response = self.client.get(PREFIX)
        self.assertEqual(response.status_code, 200)
        html = response.data.decode()
        self.assertIn("Older post", html)
        self.assertLess(html.index("Newer post"), html.index("Older post"))

    def test_list_posts_hides_inactive(self):
        """Неактивні пости у списку не відображаються."""
        self.create_post(title="Visible post", is_active=True)
        self.create_post(title="Hidden post", is_active=False)
        response = self.client.get(PREFIX)
        self.assertIn(b"Visible post", response.data)
        self.assertNotIn(b"Hidden post", response.data)

    def test_list_posts_empty(self):
        """Порожній список: повідомлення і кнопка Add Post."""
        response = self.client.get(PREFIX)
        self.assertEqual(response.status_code, 200)
        self.assertIn("Постів поки немає".encode(), response.data)
        self.assertIn(b"Add Post", response.data)

    # --- US03: перегляд поста ---
    def test_view_post_detail(self):
        """GET /post/<id>: повна інформація про пост."""
        post_id = self.create_post(title="Detailed post", content="Full content", user_id=1)
        self.add_tag_to_post(post_id, 1)
        response = self.client.get(f"{PREFIX}/{post_id}")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Detailed post", response.data)
        self.assertIn(b"Full content", response.data)
        self.assertIn(b"user1", response.data)
        self.assertIn(b"Tech", response.data)

    # --- US04: редагування поста ---
    def test_update_post_page_prefilled(self):
        """GET /post/<id>/update: форма заповнена поточними даними."""
        post_id = self.create_post()
        response = self.client.get(f"{PREFIX}/{post_id}/update")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'value="Test post"', response.data)
        self.assertIn(b'value="2026-11-24T12:00"', response.data)
        self.assertIn(b"user2</option>", response.data)

    def test_update_post(self):
        """POST /post/<id>/update: зміни збережено, redirect, flash."""
        post_id = self.create_post()
        data = {**VALID_DATA, "title": "Updated title", "publish_date": "2026-12-01T08:30",
                "category": "news", "author_id": "2", "tags": ["2"]}
        response = self.client.post(f"{PREFIX}/{post_id}/update", data=data)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith(f"{PREFIX}/{post_id}"))

        post = self.get_posts()[0]
        self.assertEqual(post.title, "Updated title")
        self.assertEqual(post.category, "news")
        self.assertEqual(post.posted, datetime(2026, 12, 1, 8, 30))
        self.assertEqual(post.user_id, 2)
        self.assertEqual(self.get_post_tags(post_id), ["Art"])

    def test_update_post_flash(self):
        """Після редагування на сторінці поста є flash."""
        post_id = self.create_post()
        response = self.client.post(f"{PREFIX}/{post_id}/update", data=VALID_DATA, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("Пост оновлено".encode(), response.data)

    def test_update_post_invalid(self):
        """Невалідні дані: помилка, пост без змін."""
        post_id = self.create_post()
        response = self.client.post(f"{PREFIX}/{post_id}/update", data={**VALID_DATA, "title": "a"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("від 2 до 150".encode(), response.data)
        self.assertEqual(self.get_posts()[0].title, "Test post")

    # --- US05: видалення поста ---
    def test_delete_post_confirm_page(self):
        """GET /post/<id>/delete: сторінка підтвердження, пост ще існує."""
        post_id = self.create_post(title="To delete")
        response = self.client.get(f"{PREFIX}/{post_id}/delete")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Підтвердження видалення".encode(), response.data)
        self.assertIn(b"To delete", response.data)
        self.assertEqual(len(self.get_posts()), 1)

    def test_delete_post(self):
        """POST /post/<id>/delete: пост видалено, redirect, flash."""
        post_id = self.create_post()
        response = self.client.post(f"{PREFIX}/{post_id}/delete", follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("успішно видалено".encode(), response.data)
        self.assertEqual(self.get_posts(), [])

    # --- зв'язки моделей ---
    def test_user_posts_and_tag_posts(self):
        """User.posts і Tag.posts повертають пов'язані пости."""
        first = self.create_post(title="First", user_id=2)
        second = self.create_post(title="Second", user_id=2)
        self.add_tag_to_post(first, 1)
        self.add_tag_to_post(second, 1)
        with self.app.app_context():
            user = db.session.get(User, 2)
            tag = db.session.get(Tag, 1)
            self.assertEqual(sorted(p.title for p in user.posts), ["First", "Second"])
            self.assertEqual(sorted(p.title for p in tag.posts), ["First", "Second"])
            self.assertEqual(db.session.get(Post, first).user.username, "user2")

    # --- US06: 404 ---
    def test_404_not_found(self):
        """Неіснуючий пост: сторінка 404."""
        response = self.client.get(f"{PREFIX}/999")
        self.assertEqual(response.status_code, 404)
        self.assertIn(b"Page Not Found", response.data)

    def test_404_update_and_delete(self):
        """Редагування і видалення неіснуючого поста: 404."""
        self.assertEqual(self.client.get(f"{PREFIX}/999/update").status_code, 404)
        self.assertEqual(self.client.get(f"{PREFIX}/999/delete").status_code, 404)
        self.assertEqual(self.client.post(f"{PREFIX}/999/delete").status_code, 404)

    def test_404_unknown_url(self):
        """Неіснуюча сторінка: 404."""
        response = self.client.get("/no-such-page")
        self.assertEqual(response.status_code, 404)
        self.assertIn(b"Page Not Found", response.data)

if __name__ == "__main__":
    unittest.main()
