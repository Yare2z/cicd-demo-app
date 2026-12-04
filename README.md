# Локальный CI/CD в Jenkins с Docker и Ansible

Jenkins получает код из GitHub, проверяет его и собирает образ сервиса калькулятора. При включённом `DEPLOY` Ansible запускает контейнер `student-app` на том же Ubuntu-хосте, а Jenkins проверяет `/health`. Сервис в контейнере слушает `0.0.0.0:8080`. Ansible публикует его на `127.0.0.1:APP_PORT` гостевой Ubuntu.

## Подготовка Ubuntu

В той же Ubuntu, где установлен Jenkins, установите Docker Engine, Ansible и инструменты проверки из репозитория Ubuntu.

```bash
sudo apt update
sudo apt install git curl docker.io docker-buildx ansible python3-flake8 python3-coverage python3-docker
sudo systemctl enable --now docker
sudo usermod -aG docker jenkins
sudo systemctl restart jenkins
sudo -u jenkins docker info --format '{{.ServerVersion}}'
sudo -u jenkins ansible-doc -t module community.docker.docker_container
```

Учётная запись `jenkins` входит в группу `docker`, чтобы Pipeline мог обращаться к Docker без `sudo`. Обычного пользователя добавлять в эту группу для лабораторной не требуется. В ручных командах ниже доступ к Docker получает `sudo`.

Установите плагины Jenkins **Pipeline**, **Pipeline: Declarative** и **Git**, если их ещё нет. Все проверки и развёртывание выполняются в Ubuntu. Ansible использует `hosts: localhost` и `connection: local`, поэтому SSH не требуется. Модуль `community.docker.docker_container` обращается к Docker Engine через локальный сокет. Собранный образ уже есть у локального Docker Engine и запускается с `pull: never`.

```bash
git clone https://github.com/Yare2z/cicd-demo-app.git
cd cicd-demo-app
```

## Сервис и тесты

```bash
python3 -m flake8 src tests
python3 -m coverage run -m unittest discover -s tests -v
python3 -m coverage xml -o coverage.xml
```

Соберите образ и разверните его через Ansible, чтобы проверить сервис вручную. Эти команды рассчитаны на свободный порт `18080`. Если контейнер уже запущен через Jenkins, воспользуйтесь готовым сервисом на его порту.

```bash
app_image="student-app:manual-$(git rev-parse --short HEAD)"
sudo docker build -t "$app_image" .
sudo ansible-playbook -i localhost, ansible/deploy.yml -e "app_image=$app_image" -e app_port=18080
curl --fail 'http://127.0.0.1:18080/health'
curl --fail 'http://127.0.0.1:18080/add?a=2&b=3'
curl -i 'http://127.0.0.1:18080/add?a=abc&b=3'
```

`/health` возвращает HTTP 200 и `{"status": "ok"}`. `/add?a=2&b=3` возвращает HTTP 200 и `{"result": 5}`. Запрос с отсутствующим или некорректным числом возвращает HTTP 400. HTTP-тесты запускают временный сервер на свободном порту и останавливают его по завершении.

## Настройка Jenkins

1. Создайте задачу типа **Pipeline** с именем `student-cd-pipeline`.
2. В **Configure → Pipeline → Definition** выберите **Pipeline script**. В поле **Script** вставьте текущий текст [`Jenkinsfile`](Jenkinsfile) и сохраните.
3. Нажмите **Build Now**, если Jenkins ещё не показывает форму параметров. После первого запуска он создаст параметры. Следующие сборки запускайте через **Build with Parameters**.

| Параметр | Тип | Значение по умолчанию | Назначение |
| --- | --- | --- | --- |
| `REPO_URL` | Строка | `https://github.com/Yare2z/cicd-demo-app.git` | URL репозитория, который получит этап Checkout. |
| `GIT_BRANCH` | Строка | `master` | Ветка для сборки. |
| `RUN_TESTS` | Флаг | `true` | Запустить `unittest` и сформировать XML отчёт о покрытии. |
| `DEPLOY` | Флаг | `false` | После сборки образа выполнить Deploy и Verify. |
| `APP_PORT` | Строка | `18080` | Локальный порт сервиса, целое число от 1024 до 65535. |

Этапы идут в порядке **Checkout → Validate → Lint → Test → Build Image → Deploy → Verify**. Если `RUN_TESTS=false`, этап Test пропускается. Для развёртывания требуется `RUN_TESTS=true`. При `DEPLOY=false` оба этапа Deploy и Verify пропускаются. Тег образа имеет вид `student-app:BUILD_NUMBER-SHORT_SHA`. В **Console Output** доступны этапы, SHA коммита, тег и причины ошибок. В **Artifacts** выбранной сборки доступны созданные ею файлы `build-info.txt`, `lint.txt`, `tests.txt` и `coverage.xml`. Если тесты завершились с ошибкой, но успели собрать данные о покрытии, Jenkins сохраняет `coverage.xml` и останавливает Pipeline на стадии Test.

## Контрольные сценарии

Для таблицы используйте заданный по умолчанию `REPO_URL`. После сценария А сохраните состояние контейнера для сравнения со сценариями В и Ж.

| Сценарий | Ветка | `RUN_TESTS` | `DEPLOY` | `APP_PORT` | Ожидаемый результат |
| --- | --- | --- | --- | --- | --- |
| А. Полная сборка | `master` | `true` | `true` | `18080` | Все этапы успешны, `/health` отвечает HTTP 200. |
| Б. Только образ | `master` | `false` | `false` | `18080` | Build Image успешен, Test, Deploy и Verify пропущены. |
| В. Запрет развёртывания без тестов | `master` | `false` | `true` | `18080` | Validate останавливает сборку, состояние контейнера сохраняется. |
| Г. Ошибка теста | `broken-tests` | `true` | `true` | `18080` | Test завершается ошибкой, Build Image и Deploy пропущены. |
| Д. Ветка отсутствует | `does-not-exist` | `true` | `true` | `18080` | Checkout завершается ошибкой, образ для сборки отсутствует. |
| Е. Порт занят | `master` | `true` | `true` | `18081` | При занятом порте Deploy сообщает ошибку привязки, Verify пропускается. |
| Ж. Повторное развёртывание | `master` | — | — | `18080` | При повторном запуске playbook с тем же образом и портом сохраняются ID и время запуска контейнера. |

Для сценария Е займите выделенный порт в терминале Ubuntu и оставьте процесс работать до окончания сборки. Остановите его сочетанием `Ctrl+C`. Проверка порта идёт до изменения контейнера, поэтому сервис сценария А продолжает работать на `18080`.

```bash
python3 -m http.server 18081 --bind 127.0.0.1
```

После успешного сценария А проверьте состояние и доступность сервиса в Ubuntu.

```bash
sudo docker ps --filter 'name=^/student-app$'
curl --fail 'http://127.0.0.1:18080/health'
curl --fail 'http://127.0.0.1:18080/add?a=2&b=3'
```

Для сценария Ж укажите тег из `build-info.txt` успешной сборки. Запустите команды из корня репозитория в Ubuntu. Запишите `Id` и `StartedAt` после каждого запуска. Совпадение этих значений подтверждает, что Ansible сохранил тот же работающий экземпляр. Задача проверки `/health` ждёт HTTP 200 и значения `status: ok`.

```bash
app_image='student-app:BUILD_NUMBER-SHORT_SHA'  # подставьте фактический тег
ansible-playbook -i localhost, ansible/deploy.yml --syntax-check
sudo ansible-playbook -i localhost, ansible/deploy.yml -e "app_image=$app_image" -e app_port=18080
sudo docker inspect --format '{{.Id}} {{.State.StartedAt}}' student-app
sudo ansible-playbook -i localhost, ansible/deploy.yml -e "app_image=$app_image" -e app_port=18080
sudo docker inspect --format '{{.Id}} {{.State.StartedAt}}' student-app
sudo docker ps --filter 'name=^/student-app$'
```

Чтобы вернуться к предыдущему образу, возьмите тег рабочей сборки из её `build-info.txt`, проверьте наличие образа с `sudo docker image inspect` и передайте этот тег как `app_image` тому же playbook. Проверьте `/health` после изменения.

Для остановки и удаления учебного контейнера используйте его точное имя.

```bash
sudo docker stop student-app
sudo docker rm student-app
```

Исходный калькулятор написал Michael Saunders. Условия лицензии приведены в [`LICENSE`](LICENSE).
