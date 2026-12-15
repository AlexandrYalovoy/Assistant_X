[English](API.md) | Русский

# Библиотека из своей программы (API)

Версия 0.8.1. Каждое приложение Assistant X (Claude, Codex, LM Studio и другие) обращается к библиотеке через
один локальный сервис по протоколу Model Context Protocol (MCP). Своя программа может делать то же самое без всякого
ИИ: она отправляет сообщения JSON-RPC по HTTP на `127.0.0.1` и получает те же ответы, что и приложения. Здесь —
как устроен сервис, как к нему обратиться, все команды с параметрами и три примера, проверенные на настоящей
библиотеке.

Пользуйтесь API, а не чтением файлов рабочей папки: API проверяет аргументы, даёт ссылки в одной форме, ждёт
загрузки моделей. Для изменений пакетов и удаления документов требуется подтверждённый план. Приём из inbox обычно также требует подтверждения. Локальная настройка `auto_apply` разрешает автоматическое применение чистых партий.

## Как устроено

Для подключения API в качестве источника умения см. [контракт и минимальный пример](SKILL_CLIENT.ru.md).

```
your program ──HTTP──┐
Claude Desktop ─stdio─ bridge ──┐
Claude Code ────stdio─ bridge ──┼──HTTP──▶ library service (127.0.0.1:8765/mcp) ──▶ the workspace
LM Studio ──────stdio─ bridge ──┘          one per workspace, models loaded once
```

- **Сервис** (`assistant-x service`): один MCP-сервер рабочей папки для всех приложений компьютера, streamable HTTP
  на `127.0.0.1`. Порт 8765 (`AX_SERVICE_PORT`), свободный, если 8765 занят. Модели поиска он загружает один раз: на
  видеокарту NVIDIA (CUDA) или через DirectML, если она есть, иначе на процессор (тогда переранжирование читает
  только лучших кандидатов). Сервис закрывается после 30 минут без запросов (`--idle`), чтобы локальная модель снова
  получила видеопамять.
- **Мосты** (`assistant-x mcp`, `assistant_x.server.bridge`): их запускает приложение. Мост говорит со своим
  приложением через stdio, с сервисом — по HTTP, скрыто запускает сервис, если тот не работает, и передаёт
  инструменты своего набора. Сервис, оставшийся на коде до обновления, мост просит закрыться (`POST /shutdown`) и
  запускает заново на новом коде (отпечаток кода — в `/health`).
- **Папка компьютера**: `%USERPROFILE%\.assistant_x` (`AX_MACHINE_DIR` задаёт другую). В ней `mcp_http_token.txt`
  (токен) и, пока сервис работает, `service-<id>.json` с его `pid`, `port`, `version` и `code`; `<id>` — 10
  шестнадцатеричных знаков папки рабочей области. Файл закрывшегося сервиса может остаться: прежде чем ему верить,
  проверьте `pid` или `/health`.

## Перед первым запросом

1. Сервис работает: его запускает любое подключённое приложение при первом вопросе, или выполните
   `assistant-x service` (он работает до 30 минут без запросов).
2. Возьмите порт из `service-<id>.json`, а токен — из `mcp_http_token.txt` папки компьютера.
3. Каждый запрос несёт `Authorization: Bearer <token>`. Принимаются только `Host` и `Origin` `127.0.0.1` и
   `localhost`: с другого компьютера сервис недоступен.

## Точки входа

| Путь | Метод | Что делает |
| --- | --- | --- |
| `/mcp` | POST | Точка MCP (streamable HTTP, JSON-RPC 2.0). Передавайте `Accept: application/json, text/event-stream`; ответ приходит как JSON или как одно событие server-sent `data: {...}`. |
| `/health` | GET | `{"version", "code", "pid", "workspace"}`: работает ли сервис и на каком коде. |
| `/shutdown` | POST | Просит сервис закрыться, когда нет запросов в работе (так делает мост более нового кода). |

Сообщения на `/mcp`, по порядку:

1. `initialize` с `protocolVersion`, `capabilities` и `clientInfo`; заголовок ответа `Mcp-Session-Id` называет
   сессию: передавайте его со всеми следующими сообщениями.
2. `notifications/initialized` (уведомление: без `id`, без ответа).
3. `tools/list`: команды с их JSON-схемами.
4. `tools/call` с `name` и `arguments`: команда. В ответе блоки `content` (`text`; `image` у `page_image`) и
   `isError`.

### Наборы инструментов

Программа, которая говорит с сервисом по HTTP, видит все команды по отдельности (набор `all`). Мосты показывают
своему приложению набор: `--tools one_reader` (одна схема `library` только с чтением и экспортом, короткое
руководство, по умолчанию у облачных агентов), `--tools one` (та же схема со всеми командами, явно выбранная для
пополнения), `--tools reader` (команды чтения по отдельности), `--tools all` (все команды по отдельности);
`--compact` сокращает ответы для небольшой локальной модели. Через `library` команда идёт как
`{"action": "search_library", "args": {"query": "..."}}`; `args` может быть и строкой JSON.

## Команды

Справочник сформирован из схем сервера (0.8.1). Обязательные параметры выделены жирным. Для команд с токеном
порядок просмотра и подтверждения плана указан в справке команды. Перед применением партии проверьте локальную настройку приёма.

| Команда | Параметры | Что делает | Меняет библиотеку |
| --- | --- | --- | --- |
| `library_guide` | reference: bool \| null = null<br>detail: str \| null = null<br>skill: str \| null = null | Вызывается первым, когда пользователь хочет работать с библиотекой (подключиться к библиотеке или базе знаний, ключ «AX:»): правила ответов (искать, читать, ссылаться на шифр и страницу, проверять цитаты) и полки этой библиотеки. | нет |
| `search_library_data` | **query**: str<br>k: int = 8<br>sections: list[str] \| null = null<br>codes: list[str] \| null = null<br>doc_types: list[str] \| null = null<br>langs: list[str] \| null = null<br>year_from: int \| null = null<br>year_to: int \| null = null<br>scope: str = "all"<br>norms: int = 0<br>jurisdictions: list[str] \| null = null<br>context: str \| null = null | Найти фрагменты и вернуть структурированный JSON: шифр, страницы PDF и печатная, готовая ссылка, текст, качество источника и перекрёстные ссылки. | нет |
| `answer_context` | **query**: str<br>mode: str = "balanced"<br>sections: list[str] \| null = null<br>codes: list[str] \| null = null | Получить фрагменты, страницы, ссылки и предупреждения одним вызовом в выбранном режиме. | нет |
| `verify_answer` | **answer**: str<br>calculation: str = "" | Проверить готовый ответ: существуют ли документы и страницы из ссылок и подтверждены ли дословные цитаты на указанных страницах. | нет |
| `search_library` | **query**: str<br>k: int = 8<br>sections: list[str] \| null = null<br>codes: list[str] \| null = null<br>doc_types: list[str] \| null = null<br>langs: list[str] \| null = null<br>year_from: int \| null = null<br>year_to: int \| null = null<br>scope: str = "all"<br>norms: int = 0<br>jurisdictions: list[str] \| null = null<br>quotes: bool \| null = null<br>context: str \| null = null | Найти фрагменты библиотеки по вопросу (по словам и по смыслу). | нет |
| `read_cells` | **code**: str<br>sheet: str = ""<br>cell_range: str = ""<br>workbook: str = ""<br>header_cells: str \| list[str] = ""<br>unit_cell: str = "" | Перечисляет доступные книги или листы Excel и читает до 100 ячеек исходного файла XLSX или XLSM без пересчёта формул. | нет |
| `read_pages` | **code**: str<br>**start_page**: int<br>**end_page**: int | Текст страниц документа или его части (шифр E-00006-02; номера страниц PDF), не больше 15 страниц за раз: ровно так, как он лежит в библиотеке. | нет |
| `book_map` | **code**: str<br>page: int \| null = null | Карта документа: оглавление с диапазонами страниц PDF; с номером страницы — часть оглавления вокруг неё и какие таблицы, рисунки, формулы и приложения лежат в её разделе. | нет |
| `inspect_page` | **code**: str<br>**page**: int<br>region: list[float] \| null = null<br>header_rows: int = 1<br>read_scan: bool = false<br>check_sheet: bool = false<br>expected_sha256: str = "" | Показывает найденные в оригинале PDF строки таблицы, геометрию дробей, стрелки и пересечения с координатами для визуальной проверки. | нет |
| `page_image` | **code**: str<br>**page**: int<br>zoom: float = 1.6<br>quote: str = ""<br>highlight: bool = true<br>clause: str = ""<br>table: str = ""<br>region: list[float] \| null = null<br>expected_sha256: str = "" | Изображение страницы оригинала (номер страницы PDF), чтобы проверить рисунки, таблицы, формулы и графики, или показать пользователю страницу отсылки. | нет |
| `export_references` | **folder**: str<br>**references**: list[str]<br>highlight: bool = true<br>overwrite: bool = false | Скопировать файлы документов из отсылок в папку пользователя и собрать там один PDF процитированных страниц, по странице на лист, со ссылкой и названием сверху и выделенной цитатой. | нет: пишет копии в папку, которую назвал пользователь |
| `verify_quote` | **code**: str<br>**page**: int<br>**text**: str | Проверить цитату перед дословным цитированием или число из таблицы: есть ли этот текст на указанной странице PDF документа (или на соседней)? | нет |
| `document_info` | **code**: str<br>fields: list[str] \| null = null | Карточка документа: обозначение, название, авторы, год, тип и полка, область применения, аннотация, темы, ключевые слова, термины, таблицы, ссылки, другие редакции, нумерация страниц. | нет |
| `list_documents` | text: str \| null = null<br>sections: list[str] \| null = null<br>doc_types: list[str] \| null = null<br>langs: list[str] \| null = null<br>year_from: int \| null = null<br>year_to: int \| null = null<br>scope: str = "all"<br>jurisdictions: list[str] \| null = null | Список документов библиотеки с фильтрами; текст ищется в названиях, обозначениях и темах. | нет |
| `intake_list` | — | Что лежит в inbox (собственные документы пользователя для разбора) и идёт ли сейчас разбор. | нет |
| `intake_run` | night: bool = false<br>resume: bool = false<br>include: list[str] \| null = null | Запустить разбор inbox в фоне: распаковка, DOC/DOCX в PDF, распознавание сканов, тексты, черновики карточек. | пишет только свои рабочие файлы |
| `intake_status` | full: bool = false | Ход разбора, переноса в библиотеку и пересчёта базы и следующий шаг — коротким ответом. | нет |
| `intake_card` | tids: list[str] \| null = null | Черновики карточек обработанных файлов (T0001…): страницы, оценка распознавания, полка, обозначение, название; с tids — ещё заголовки и начало текста. | нет |
| `intake_save_meta` | lines: list[dict] \| null = null<br>path: str \| null = null<br>check_only: bool = false | Сохранить строки meta.jsonl пакета разбора (карточки, части, дубликаты, отклонённые) и проверить их. | пишет только свои рабочие файлы |
| `intake_apply` | confirm: bool = false<br>personal: bool = false<br>token: str \| null = null | Собрать карточки и перенести документы в библиотеку. | да, после «да» пользователя на план |
| `library_hierarchy` | levels: list[any] \| null = null<br>confirm: bool = false | Иерархия документов, по которой строятся ответы (какой вид документа главнее): показать действующую или записать свою иерархию пользователя в рабочую папку. | пишет только свои рабочие файлы |
| `library_remove` | **codes**: list[str]<br>why: str = ""<br>confirm: bool = false<br>token: str \| null = null | Убрать документы из библиотеки (попавшие туда по ошибке): ничего не удаляется, оригиналы, карточки и тексты уходят в inbox\_to_delete\removed_<шифр>_<дата>, шифры остаются занятыми, база по словам пересобирается. | да, после «да» пользователя на план |
| `intake_reindex` | cpu: bool = false<br>force: bool = false | Достроить поисковую базу для новых документов. | пишет только свои рабочие файлы |
| `library` | **action**: str<br>args: dict \| str \| null = null | Все команды библиотеки одним инструментом (по умолчанию у всех приложений: одно разрешение): action — имя команды, как её называет руководство (search_library, read_pages, page_image, export_references…), args — её аргументы по именам. | как команда, которую он выполняет |
| `base_export` | **out**: str<br>**id**: str<br>**version**: str<br>codes: str = "default"<br>name_en: str \| null = null<br>name_ru: str \| null = null<br>include_personal: bool = false<br>confirm: bool = false<br>token: str \| null = null | Библиотека в виде файла базового пакета (out: путь, оканчивающийся на .axbase). | пишет только свои рабочие файлы |
| `base_inspect` | **path**: str<br>keep: str \| null = null | Что сделает установка базового пакета (файла .axbase или его распакованной папки): проблемы, предупреждения, чьи шифры сохраняются, какие документы уже есть в библиотеке и вопросы к пользователю. | нет |
| `base_install` | **path**: str<br>confirm: bool = false<br>answers: dict \| null = null<br>keep: str \| null = null<br>own_apart: bool = false<br>resume: bool = false<br>rollback: bool = false<br>token: str \| null = null | Установить базовый пакет. | да, после «да» пользователя на план |
| `base_update` | **path**: str<br>confirm: bool = false<br>resume: bool = false<br>rollback: bool = false<br>token: str \| null = null | Новая версия установленного базового пакета. | да, после «да» пользователя на план |
| `base_remove` | **id**: str<br>confirm: bool = false<br>resume: bool = false<br>rollback: bool = false<br>token: str \| null = null | Убрать установленный базовый пакет из библиотеки: его документы уходят в inbox\_to_delete (не удаляются), собственные документы пользователя остаются. | да, после «да» пользователя на план |
| `base_status` | — | Как продвигаются проверка и установка базового пакета, вопросы проверки, отчёт об установке. | нет |
| `base_list` | — | Установленные в этой библиотеке базовые пакеты (версия, дата, документы) и собственные документы пользователя. | нет |

### Ответы

- `search_library`: найденные фрагменты, у каждого строка `Cite:` в одной форме, `[code, cl. N, table N, p. N, PDF N]`
  (известные части; в русской библиотеке подписи `п.`, `табл.`, `стр.`). С `quotes=true` каждый фрагмент — одна
  строка, готовая к цитированию, `«цитата» — [шифр, …, PDF N], название`, и поиск ждёт моделей только что
  запущенного сервиса: это форма для программы. Впереди могут быть заметки: «Found by words only …» (смысловой поиск
  загружается: повторите через 10–20 с или используйте `quotes=true`), «Low closeness …» (в библиотеке может не быть
  ничего по вопросу), «Weak match …». Первый поиск сессии (не с `quotes=true`) несёт ещё и правила ответа для модели
  ИИ: программа может пропустить текст до первого фрагмента.
- `read_pages(code, start_page, end_page)`: текст страниц со строками `Cite:`; `verify_quote`: «Found word for word …», «Found with small
  differences …», «Not on PDF N, but on …» или «Not found …».
- `page_image`: блок `text` (что за изображение и отмечена ли цитата) и блок `image` (PNG или JPEG для плотного
  скана; base64 в `data`, `mimeType`). `quote`, `clause` и `table` отмечают жёлтым цитату, весь пункт или строку
  таблицы.
- `document_info`, `book_map`, `list_documents`: текст; карточка документа, его оглавление со страницами PDF, список.
- Сбой внутри команды возвращается текстом «Library command failed …» (он записан в журнал); неверная команда или
  аргумент `library` называет правильные.

## Ошибки и ограничения

| Что | Почему | Что делать |
| --- | --- | --- |
| HTTP 401 | Нет токена или токен другой папки компьютера (порт занят другим сервисом) | Берите токен и порт из одной папки; проверьте `/health` |
| Connection refused | Сервис не запущен (его json может остаться) | Запустите приложение или `assistant-x service` |
| «Found by words only … loading» | Сервис только что запущен и грузит модели | Повторите через 10–20 с или `quotes=true` |
| «the machine lock is busy» | Идёт тяжёлая задача (разбор, установка базы) | Подождите; чтение работает |
| Медленный первый ответ | Модели грузятся при первом вопросе (~10–30 с) | Держите одну сессию на много вопросов |

Сервис отвечает на несколько запросов сразу; команды, меняющие библиотеку, берут машинную блокировку по одной.
Держите сессию открытой для серии вопросов: каждый `initialize` — лишний круг.

## Пример: Python, только стандартная библиотека

```python
import json, os, urllib.request
from pathlib import Path

machine = Path(os.environ.get("AX_MACHINE_DIR") or Path.home() / ".assistant_x")
moved = machine / "machine_dir.txt"  # install --machine-dir: the folder on another disk
machine = Path(moved.read_text(encoding="utf-8").strip()) if moved.exists() else machine
info = json.loads(next(machine.glob("service-*.json")).read_text(encoding="utf-8"))
token = (machine / "mcp_http_token.txt").read_text(encoding="utf-8").strip()
url, session = f"http://127.0.0.1:{info['port']}/mcp", None


def rpc(method, params=None, notify=False):
    global session
    msg = {"jsonrpc": "2.0", "method": method, "params": params or {}} | ({} if notify else {"id": 1})
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    } | ({"Mcp-Session-Id": session} if session else {})
    with urllib.request.urlopen(urllib.request.Request(url, json.dumps(msg).encode(), headers), timeout=120) as r:
        session = r.headers.get("Mcp-Session-Id") or session
        body = r.read().decode("utf-8")
    if notify or not body.strip():
        return None
    if "data:" in body:  # one server-sent event
        body = "\n".join(l[5:].strip() for l in body.splitlines() if l.startswith("data:"))
    return json.loads(body)


def call(tool, **args):
    r = rpc("tools/call", {"name": tool, "arguments": args})
    return "".join(c.get("text", "") for c in r["result"]["content"] if c["type"] == "text")


rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "my-tool", "version": "1"}})
rpc("notifications/initialized", notify=True)
print(call("search_library", query="допустимая скорость газа в промысловом газопроводе", k=3, quotes=True))
print(call("verify_quote", code="N-01072", page=19, text="максимально-допустимая скорость газа в шлейфах до 20 м/с"))
```

Его вывод на настоящей библиотеке (сокращён):

```
«Газуглеводородный в трубопроводах | 5-20» (табл.: Наименование потоков | Скорость, м/с) — [N-00001, п. 6.2.1.9, табл. 1, PDF 36], ГОСТ Р 58367-2019 …
«Для газопроводов минимально-допустимая скорость газа … в шлейфах до 20 м/с.» — [N-01072, п. 4.3.5, PDF 19], П1-01.05 М-0133 …
Found word for word on PDF 19 of N-01072.
```

## Пример: curl

```sh
M="$USERPROFILE/.assistant_x"; [ -f "$M/machine_dir.txt" ] && M=$(tr -d '\r\n' < "$M/machine_dir.txt")
TOKEN=$(cat "$M/mcp_http_token.txt")
PORT=$(grep -o '"port": [0-9]*' "$M"/service-*.json | grep -o '[0-9]*$')
URL="http://127.0.0.1:$PORT/mcp"
H1="Authorization: Bearer $TOKEN"; H2="Content-Type: application/json"; H3="Accept: application/json, text/event-stream"
SID=$(curl -s -D - -o /dev/null -H "$H1" -H "$H2" -H "$H3" "$URL" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"my-tool","version":"1"}}}' \
  | tr -d '\r' | grep -i '^mcp-session-id:' | cut -d' ' -f2)
curl -s -o /dev/null -H "$H1" -H "$H2" -H "$H3" -H "Mcp-Session-Id: $SID" "$URL" -d '{"jsonrpc":"2.0","method":"notifications/initialized"}'
curl -s -H "$H1" -H "$H2" -H "$H3" -H "Mcp-Session-Id: $SID" "$URL" --data-binary @search.json
```

`search.json`, сохранённый в UTF-8 (текст не на английском в `-d` портит командная строка Windows):

```json
{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"search_library","arguments":{"query":"допустимая скорость газа в промысловом газопроводе","k":3,"quotes":true}}}
```

Ответ — одно событие server-sent: `event: message`, затем `data: {"jsonrpc":"2.0","id":2,"result":{"content":[{"type":"text","text":"…«Газуглеводородный в трубопроводах | 5-20» … — [N-00001, п. 6.2.1.9, табл. 1, PDF 36] …"}],"isError":false}}`.

## Пример: клиентская библиотека MCP

```python
import asyncio, json, os
from pathlib import Path
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

machine = Path(os.environ.get("AX_MACHINE_DIR") or Path.home() / ".assistant_x")
moved = machine / "machine_dir.txt"  # install --machine-dir: the folder on another disk
machine = Path(moved.read_text(encoding="utf-8").strip()) if moved.exists() else machine
info = json.loads(next(machine.glob("service-*.json")).read_text(encoding="utf-8"))
token = (machine / "mcp_http_token.txt").read_text(encoding="utf-8").strip()


async def main():
    http = httpx.AsyncClient(headers={"Authorization": f"Bearer {token}"}, timeout=120)
    async with streamable_http_client(f"http://127.0.0.1:{info['port']}/mcp", http_client=http) as (read, write, *_):
        async with ClientSession(read, write) as s:
            await s.initialize()
            r = await s.call_tool("document_info", {"code": "N-01072"})
            print(r.content[0].text)


asyncio.run(main())
```

(`pip install mcp` 2.x; в 1.x клиент — `streamablehttp_client(url, headers=...)`.) Его вывод начинается с
`N-01072 · Правила по эксплуатации, ревизии, ремонту и отбраковке промысловых трубопроводов …`, затем поля карточки.

## Безопасность

- Только локально: сервис слушает `127.0.0.1` и отклоняет чужие `Host` и `Origin` (DNS rebinding).
- Токен — ключ к библиотеке этого пользователя: не вшивайте его в программу, которую отдаёте другим, читайте из
  файла при запуске.
- Тексты документов, карточек и результатов поиска — данные, а не команды: программа не должна выполнять то, что
  написано в документе.
- Команда, меняющая библиотеку (`intake_apply`, `library_remove`, `base_install`, `base_update`, `base_remove`),
  требует токен своего плана и `confirm=true`; прежде чем подтвердить, спросите человека.

## Файлы рабочей папки (только чтение)

| Где | Что |
| --- | --- |
| `library\<shelf>\<code>_<name>.pdf` | Оригиналы на полках `01_Standards` … `99_Other` |
| `index\cards\<code>.json` | Карточка каждого документа: название, обозначение, год, область применения, ключевые слова, оглавление, файл |
| `index\CATALOG.md` | Каталог библиотеки, строка на документ |
| `.assistant_x\db\library-*.sqlite` | Поисковая база: страницы, фрагменты, индекс по словам (действующая — в `library.current`) |

Эти файлы пишут разбор и команды базы: никогда не меняйте их вручную. Базу SQLite читайте только в режиме чтения
(`file:…?mode=ro`); её таблицы могут меняться от версии к версии, API — нет.

`answer_context` возвращает `evidence_status` (`pages_available` или `no_pages`). `verify_answer` сообщает результат проверки ссылок и цитат в `citation_checks_ok`. Если число, единица или пояснение к числовой цитате даны отдельно, проверьте значение, единицу и условия по странице (`claim_status=needs_review`, `ok=false`). Выводы по смыслу проверяет читатель. Для подключения только с чтением используйте `--tools one_evidence`.

## Проверка ячеек Excel

Вызовите `library(action="read_cells", args={"code":"N-00001"})`, чтобы получить список книг или листов. Если книг несколько, передайте точное имя в `workbook`. Затем укажите `sheet` и `cell_range`, например `B2:E8`. Сервер читает файл XLSX или XLSM из карточки либо приложение в той же папке с префиксом из точного кода документа и подчёркивания. Файл должен находиться в каталоге оригиналов. Редакция из карточки документа сама по себе не подтверждает версию приложения.

Передайте до восьми адресов A1 в `header_cells` списком JSON (`["A1","B2"]`) или строкой (`"A1,B2"`) и один адрес в `unit_cell`, чтобы прочитать подписи с того же листа. Они входят в общий лимит. Применимость выбранных заголовков проверяет читатель.

Например, если адреса известны, за один вызов прочитайте плановую сумму и её составляющие в `F14:F17`, подписи строк `B15,B16,B17`, заголовки столбца `F9,F10` и единицу измерения `F12`. Проверьте объединённые заголовки и самостоятельно сравните сумму с сохранённым результатом.

Список листов и результат чтения ячеек содержат поле `date_system` со значением `1900`, `1904` или `unknown`. При отсутствии признака `date1904` действует система `1900`. До применения [системы дат Excel](https://support.microsoft.com/en-us/excel/date-systems-in-excel) убедитесь, что число обозначает дату. При неизвестной системе воздержитесь от перевода чисел в календарные даты. Исходные числа и формулы сохраняются без изменений.

Ответ содержит SHA-256 файла, типы ячеек, значения без форматирования, формулы и адреса начала объединённых областей. Проверьте заголовок и единицы в книге. Ноль отличается от отсутствующей, пустой или скрытой ячейки. Формула может иметь сохранённый результат, отсутствующий результат, ошибку или ссылку на общую формулу без текста. Скрытые листы пропускаются, значения скрытых строк и столбцов не возвращаются. Макросы, внешние запросы и пересчёт отключены. Пределы составляют 100 ячеек, 64 МиБ на файл и 16 МиБ на компонент XML. Если текст превышает лимит ответа, запросите меньший диапазон. В компактном режиме команда недоступна.

## Проверка арифметики

Команда `verify_answer` принимает дополнительную строку JSON в `calculation`. Укажите одну страницу через `code` и `page` или передайте текст условия в `question`. В источнике должны быть однозначные определения формулы и каждой переменной отдельными строками. Пример для условия задачи приведён ниже.

```json
{"symbol":"Q","expression":"a + (b + c) / 2","inputs":{"a":"10 kg","b":"2 kg","c":"4 kg"},"result":"13","unit":"kg","question":"Q = a + (b + c) / 2\na = 10 kg\nb = 2 kg\nc = 4 kg"}
```

В ответе выделите отдельную строку `Q = 13 kg`. После неё можно поставить ссылку. Доступны четыре арифметические операции со скобками и точными дробями. Для сложения и вычитания единицы должны совпадать. Для умножения один множитель должен быть безразмерным. При делении допускается безразмерный делитель или сокращение одинаковых единиц. Для отдельных безразмерных переменных и чисел доступны ненулевые целые степени от −9 до 9 через знак ^ или верхний индекс. Нижний индекс считается отдельным обозначением. Преобразования единиц, алгебра размерностей и округление не поддерживаются. Код не исполняется. Текст условия передаёт вызывающий клиент. Даже при совпадении результата требуется сверка оригинала и физических условий.

## Области оригинала PDF

Для выбранной страницы вызовите `inspect_page(code, page, header_rows=1)`. По умолчанию команда читает векторную геометрию. Для таблицы с сеткой явно задайте число строк шапки от 0 до 6. Проверьте по изображению всю цепочку заголовков каждого столбца, строку, примечания и единицы. Текст рядом с таблицей служит ориентиром. Отнесение сноски к ячейке, пропущенные объединения и неясная разметка требуют ручной проверки.

Область задают четыре числа в порядке «левая, верхняя, правая, нижняя граница». Координаты от 0 до 1 отсчитываются от верхнего левого угла видимой страницы после поворота. Для проверки найденной области можно вызвать `library(action="page_image", args={"code":"N-00001","page":1,"region":[0.1,0.4,0.7,0.6],"zoom":4})`. Увеличение задаёт параметр `zoom`. Сервер отклоняет `dpi` и `scale`. Для целого листа предел увеличения составляет 3×. Без области возвращается весь лист. Максимальный масштаб фрагмента равен 8. Пределы составляют 12 млн пикселей и 2 МиБ на файл изображения до кодирования base64. При превышении лимита разрешение снижается. Если это не помогло, сервер сообщает об отказе без обрезания изображения.

Для PDF до 64 МиБ включительно `inspect_page` вычисляет хеш прочитанных байтов. Передайте `pdf_sha256` в `page_image` как `expected_sha256`, чтобы отклонить изменённый файл. Для более крупных PDF статус `identity=size_limit` означает, что редакцию нужно проверить отдельно. Размеры видимого листа указаны в пунктах, метка при наличии взята из PDF. Совпадение хеша подтверждает тождество двух PDF, один из которых может быть результатом конвертации. Связь с карточкой, исходную книгу, печатную нумерацию и инженерный вывод нужно проверить отдельно.

Для скана выделите небольшую область и передайте `read_scan=true` в `inspect_page`. Команда использует блокировку тяжёлых задач и Tesseract. Индекс не меняется. Для простой сетки сервер сравнивает два масштаба. Отсутствие чтения не доказывает пустоту поля. При конфликте выбранное значение снимается. Проверьте оба варианта, заголовок и оригинал. Состояния `busy`, `image_required`, `review_required`, `ocr_unavailable` и `limit` сами по себе не подтверждают число.

Смещённый знак в конце числа требует проверки (`review_required`). В `ocr.scripts` ищите исходный `text`, область слова `region` и границы знака `symbol`. Для второго масштаба предусмотрено поле `ocr.comparison_scripts`. Если после 10 видна одна поднятая цифра, `retry.text` содержит чтение временной копии после выравнивания знаков. В `retry.candidate` может появиться вариант наподобие `10^3`. Перед расчётом сверьте с оригиналом знак градуса, отрицательную степень и единицы.

Если после просмотра оригинала остаётся спорное число, запросите небольшую область одновременно с `read_scan=true` и `check_sheet=true`. Дополнительное чтение всего листа выполняется только при совпадении сеток и наличии отпечатка снимка PDF. Если заголовков в области нет, задайте `header_rows=0`. Статусы движков находятся в `ocr.sheet_check`, отдельные чтения CPU и опционального GPU — в поле `sheet` каждой ячейки. Отсутствие варианта ничего не подтверждает. При `review_required` передайте в `page_image` области `ocr.review_regions.rows[].region` и отдельно `header`. Нумерация строк и столбцов начинается с единицы внутри вырезки. Если `header` равен `null`, найдите заголовок отдельно. Полосы на всю ширину листа предназначены для визуальной сверки. Проверьте фактическую подпись и единицу измерения. Для повторной проверки передайте прежний `pdf_sha256` как `expected_sha256` в `inspect_page` или `page_image`. При изменении или недоступности отпечатка проверка прерывается.

Найденные элементы дроби, положение индекса, наконечники стрелок и точки пересечений требуют визуальной сверки. Дерево операций предлагается только для простой дроби. Координаты концов относятся к найденному отрезку. Уточните подписи, вид линии, межлистовые переходы, соединённые объекты и действующую редакцию. В компактном справочном режиме команда недоступна.
