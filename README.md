# WP App Password Creator

Автоматично створює Application Passwords для WordPress REST API через браузер (Playwright).

## Вимоги

- Python 3.11+
- WordPress 5.6+ з увімкненим HTTPS

## Встановлення

```bash
pip3 install -r requirements.txt
playwright install chromium
```

## Використання

### 1. Заповни `sites.csv`

```csv
url,username,password,app_password
https://mysite.com,admin,my_password,
https://site2.com,editor,pass123,
```

- `app_password` залиш порожнім — скрипт заповнить сам
- Якщо `app_password` вже заповнений — сайт буде пропущений

### 2. Запусти скрипт

```bash
python3 create_app_passwords.py
```

### 3. Результат

Скрипт запише згенерований пароль прямо в `sites.csv`:

```csv
url,username,password,app_password
https://mysite.com,admin,my_password,FCRS B5f1 kR8I FXy8 gdFA pxc2
```

## Налаштування

У файлі `create_app_passwords.py`:

| Змінна | За замовчуванням | Опис |
|---|---|---|
| `APP_NAME` | `"REST API"` | Назва пароля в профілі WP |
| `HEADLESS` | `True` | `False` — відкриває браузер (для дебагу) |
| `TIMEOUT_MS` | `15000` | Таймаут на повільні сайти (мс) |

## Використання App Password

```
Authorization: Basic base64(username:app_password)
```

Приклад запиту:

```bash
curl https://mysite.com/wp-json/wp/v2/posts \
  -u "admin:FCRS B5f1 kR8I FXy8 gdFA pxc2"
```