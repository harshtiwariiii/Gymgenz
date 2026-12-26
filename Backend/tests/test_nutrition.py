from decimal import Decimal

API = "/api/v1"


def _food(client, headers, q):
    return client.get(f"{API}/nutrition/foods?q={q}", headers=headers).json()[0]


def test_member_logs_a_bowl_and_edits_the_grams(client, auth):
    me = auth("member@gymflow.example.com")
    dal = _food(client, me, "toor")
    assert dal["serving_name"] == "katori" and Decimal(dal["serving_grams"]) == 150
    # No grams sent: one default serving (a 150 g katori) is logged.
    entry = client.post(f"{API}/nutrition/logs", headers=me, json={"food_id": dal["id"], "meal": "dinner", "log_date": "2026-11-01"})
    assert entry.status_code == 201, entry.text
    assert entry.json()["grams"] == "150.0"
    assert entry.json()["kcal"] == "157.5"  # 105 kcal/100 g x 150 g
    # The bowl was bigger: edit to 220 g and everything is recomputed.
    edited = client.patch(f"{API}/nutrition/logs/{entry.json()['id']}", headers=me, json={"grams": "220"})
    assert edited.status_code == 200
    assert edited.json()["kcal"] == "231.0"
    assert edited.json()["protein_g"] == "13.2"
    day = client.get(f"{API}/nutrition/day?log_date=2026-11-01", headers=me).json()
    assert day["totals"]["kcal"] == "231.0"
    assert day["by_meal"]["dinner"]["kcal"] == "231.0"
    assert day["target_kcal"] == 1900


def test_servings_multiplier_and_validation(client, auth):
    me = auth("member@gymflow.example.com")
    roti = _food(client, me, "roti")
    two = client.post(f"{API}/nutrition/logs", headers=me, json={"food_id": roti["id"], "servings": "2", "log_date": "2026-11-02"})
    assert two.json()["grams"] == "80.0"
    assert client.post(f"{API}/nutrition/logs", headers=me, json={"food_id": roti["id"], "grams": "0"}).status_code == 422
    assert client.post(f"{API}/nutrition/logs", headers=me, json={"food_id": roti["id"], "grams": "9000"}).status_code == 422
    assert client.delete(f"{API}/nutrition/logs/{two.json()['id']}", headers=me).status_code == 204


def test_trainer_coaches_member_and_sets_target(client, auth):
    trainer = auth("trainer@gymflow.example.com")
    rohan = client.get(f"{API}/members?q=Rohan", headers=trainer).json()[0]
    paneer = _food(client, trainer, "paneer bhurji")
    r = client.post(f"{API}/nutrition/logs", headers=trainer, json={"member_id": rohan["id"], "food_id": paneer["id"], "grams": "125.5", "meal": "breakfast"})
    assert r.status_code == 201 and r.json()["kcal"] == "288.7"
    target = client.put(f"{API}/nutrition/target", headers=trainer, json={"member_id": rohan["id"], "daily_kcal_target": 2800})
    assert target.json()["target_kcal"] == 2800
    # Staff must say which member.
    assert client.get(f"{API}/nutrition/day", headers=trainer).status_code == 422
    # Receptionists don't do coaching.
    assert client.get(f"{API}/nutrition/day?member_id={rohan['id']}", headers=auth("reception@gymflow.example.com")).status_code == 403


def test_trend_has_one_row_per_day(client, auth):
    rows = client.get(f"{API}/nutrition/trend?days=7", headers=auth("member@gymflow.example.com")).json()
    assert len(rows) == 7
    assert Decimal(rows[-1]["kcal"]) > 0  # seeded food for today


def test_extra_oil_adds_45_kcal_per_teaspoon(client, auth):
    me = auth("member@gymflow.example.com")
    dal = _food(client, me, "toor")
    entry = client.post(f"{API}/nutrition/logs", headers=me, json={"food_id": dal["id"], "grams": "150", "extra_oil_tsp": "2", "log_date": "2026-11-02"})
    assert entry.status_code == 201, entry.text
    # 157.5 kcal of dal + 2 tsp oil (2 x 45 kcal, 2 x 5 g fat)
    assert entry.json()["kcal"] == "247.5" and entry.json()["fat_g"] == "13.8" and entry.json()["extra_oil_tsp"] == "2.0"
    lighter = client.patch(f"{API}/nutrition/logs/{entry.json()['id']}", headers=me, json={"extra_oil_tsp": "0"}).json()
    assert lighter["kcal"] == "157.5" and lighter["fat_g"] == "3.8"
    assert client.post(f"{API}/nutrition/logs", headers=me, json={"food_id": dal["id"], "extra_oil_tsp": "11"}).status_code == 422


def test_food_logs_cannot_be_in_the_future(client, auth):
    me = auth("member@gymflow.example.com")
    dal = _food(client, me, "toor")
    r = client.post(f"{API}/nutrition/logs", headers=me, json={"food_id": dal["id"], "log_date": "2099-01-01"})
    assert r.status_code == 422 and "future" in r.json()["detail"]


def test_gym_edits_and_deletes_its_own_foods_only(client, auth):
    coach = auth("trainer@gymflow.example.com")
    food = client.post(f"{API}/nutrition/foods", headers=coach, json={"name": "Bareilly kachori", "kcal_per_100g": "400", "serving_name": "piece", "serving_grams": "70"}).json()
    fixed = client.patch(f"{API}/nutrition/foods/{food['id']}", headers=coach, json={"kcal_per_100g": "380", "name_hi": "कचौड़ी"})
    assert fixed.status_code == 200 and Decimal(fixed.json()["kcal_per_100g"]) == 380 and fixed.json()["name_hi"] == "कचौड़ी"
    shared = _food(client, coach, "toor")
    assert client.patch(f"{API}/nutrition/foods/{shared['id']}", headers=coach, json={"kcal_per_100g": "1"}).status_code == 403
    assert client.delete(f"{API}/nutrition/foods/{shared['id']}", headers=coach).status_code == 403
    me = auth("member@gymflow.example.com")
    assert client.patch(f"{API}/nutrition/foods/{food['id']}", headers=me, json={"kcal_per_100g": "1"}).status_code == 403
    # A food that has been logged can't be deleted (history would lose its name).
    log = client.post(f"{API}/nutrition/logs", headers=me, json={"food_id": food["id"], "log_date": "2026-11-03"}).json()
    assert client.delete(f"{API}/nutrition/foods/{food['id']}", headers=coach).status_code == 409
    client.delete(f"{API}/nutrition/logs/{log['id']}", headers=me)
    assert client.delete(f"{API}/nutrition/foods/{food['id']}", headers=coach).status_code == 204
