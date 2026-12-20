from fastapi.testclient import TestClient
from news_api.main import create_app


def test_reader_access(tmp_path,reg_code):
    app = create_app(f"sqlite:///{tmp_path / 'reader.db'}", tmp_path / "media")
    with TestClient(app) as client:
        account = dict(email="READER@gmail.com", password="sample-test-password")
        registration = dict(**account, username="myreader",code=reg_code(client,account["email"],"myreader",account["password"]))
        path = "/reader-auth/"
        assert client.post(path + "register", json=registration).status_code == 403
        client.headers["X-Arko-Reader"] = "1"
        assert client.get(path + "me").json()["email"] is None
        assert client.post(path + "register", json={**registration, "role": "super_admin"}).status_code == 422
        assert client.post(path + "register", json={**registration, "password": "short"}).status_code == 422
        assert client.post(path+"register",json=account).status_code==422
        assert client.post(path+"register",json={**registration,"email":"me@other.test"}).status_code==422
        signup = client.post(path + "register", json=registration)
        assert signup.status_code == 201
        assert "HttpOnly" in signup.headers["set-cookie"]
        assert client.post(path + "register", json=registration).status_code == 409
        assert client.get(path + "me").json() == {"email": "reader@gmail.com", "username":"myreader", "application":None}
        assert client.post("/auth/login", json=account).status_code == 401
        for change in [dict(username="MYREADER",email="other@gmail.com"),dict(username="someone",email="rea.der@gmail.com")]:
            assert client.post(path+"register",json={**registration,**change}).status_code==409
        token = client.cookies["arko_reader"]
        assert client.get("/admin/users", headers={"Authorization": "Bearer " + token}).status_code == 401
        assert client.post(path + "logout").status_code == 200
        assert client.get(path + "me", headers={"cookie": "arko_reader=" + token}).json()["email"] is None
        assert client.post(path + "login", json={**account, "password": "wrong-test-password"}).status_code == 401
        assert client.post(path + "login", json=account).status_code == 200
        assert client.cookies["arko_reader"] != token

