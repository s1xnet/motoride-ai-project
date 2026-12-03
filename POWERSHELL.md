# Завантаження проєкту через PowerShell

1. Розпакуйте ZIP. Відкрийте PowerShell саме в папці MotoRide, де видно README.md і main.py.
2. На GitHub створіть порожній репозиторій `motoride-ai-project`. Не додавайте README, .gitignore або ліцензію під час створення.
3. Перевірте наявність інструментів:

```powershell
git --version
python --version
```

4. Перевірте прототип:

```powershell
$env:PYTHONUTF8 = "1"
python main.py --user U001 --city "Відень"
python -m unittest discover -s tests -v
python scripts/evaluate.py
```

У Windows замість `python` можна використати `py -3`.

5. Замініть `YOUR_REPOSITORY_URL` на HTTPS-посилання щойно створеного репозиторію:

```powershell
git init
git add .
git commit -m "Add MotoRide project and tested prototype"
git branch -M main
git remote add origin YOUR_REPOSITORY_URL
git push -u origin main
```

Якщо Git просить ім’я або email автора — укажіть власні дані командами `git config user.name` і `git config user.email` у цій папці, потім повторіть commit. При запиті авторизації пройдіть власний вхід у GitHub; паролі й токени не додавайте у файли проєкту.

Після успішного push перевірте README, схему й файли в браузері. У Classroom потрібно посилання на репозиторій та фінальний PDF-звіт. Ці інструкції самі нічого не публікують.
