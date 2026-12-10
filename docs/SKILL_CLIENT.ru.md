[English](SKILL_CLIENT.md) | Русский

# Как подключить Assistant X к другому умению

В описании умения укажите задачу, по которой приложение его выбирает. В теле задайте условие обращения к источнику. Например, умению рецензента достаточно такого SKILL.md.

```markdown
---
name: document-reviewer
description: Check design requirements against the cited project standard.
---
When the answer needs a clause or limit, consult Assistant X for page evidence
from the first question. Follow its client lookup instructions. Respect AX stop
and user opt-outs. Cite the document code, clause and PDF page you read.
```

Регистрировать имя роли в Assistant X не требуется. Найдите инструмент MCP `assistant-x library`. Один раз вызовите `library(action="library_guide", args={"detail":"evidence"})`, затем `answer_context` с вопросом. Проверьте `evidence_status` и прочитайте текст в `pages`. Значение `no_pages` означает, что подтверждающая страница не получена. Старый сервер может вернуть общее руководство. Сохраните роль рецензента и ограничьтесь чтением. Для выделенного подключения выполните `assistant-x connect APP --tools one_evidence`. Сервер и мост ограничат набор команд чтением и проверкой цитат. У обычного подключения `one_reader` также доступен экспорт.

Если MCP недоступен, а приложение имеет разрешение на локальный доступ к установленной библиотеке, выполните `assistant-x context "вопрос" --mode balanced`. Пример для Windows PowerShell:

```powershell
$python = Get-Content -LiteralPath "$env:USERPROFILE/.assistant_x/python.txt" -Encoding utf8 -TotalCount 1
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
& $python -X utf8 -m assistant_x context "question" --mode balanced
```

Читайте перенаправленный JSON как UTF-8. Используйте полученные страницы повторно в рамках вопроса. Каждый новый процесс CLI может заново загрузить модели. Повторяйте поиск только при конкретном пробеле. Даже при статусе `ok` проверьте текст и признак усечения страницы. Пустая база, отсутствие совпадений или выдача без подтверждающего текста оставляют вывод неподтверждённым. Если нет доступа ни к MCP, ни к локальной библиотеке, сообщите об этом. Для материала из интернета укажите его собственный источник.

Клиенты с управляемой папкой умений получают сгенерированный навык при подключении. Обновление программы повторно подключает настроенные клиенты. При этом штатная копия обновляется, а рядом с отредактированной вручную сохраняется `SKILL.md.new`. Загруженную вручную копию нужно заменить в приложении. Проверяйте в новом чате отдельно доступность инструмента, выбор источника моделью и страницу, на которой основан ответ.
