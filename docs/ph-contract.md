# ph-контракт: параметры ссылок на tutor.podlevskikh.com

Разбор: `assets/ph-parse.js` (чистый модуль `parsePh`, закрытые списки). Форма: `assets/ai-task-paste.js` (`#task-intake`).

| Параметр | Значения |
|---|---|
| `exam` | `ege`, `oge`; `inf` = ЕГЭ информатика (ссылки с python) |
| `subject` | `physics`, `math`, `informatics` |
| `task` | 1..40 (запасной вариант `utm_content=zadanie-N` / `oge-zadanie-N`) |
| `source` (или `utm_source`) | `physics`, `exam`, `calc`, `python`, `activities`, `praxis`, `vuzy` (и хост `<метка>.podlevskikh.com`) |
| `err` (синоним `mistake`) | тип ошибки, ключ из `ERRS`, регистр и пробелы по краям не важны |

Форма заявки (`assets/zayavka.js`): `exam`+`subject` выбирают экзамен; без них на главной и на ph-блоке учитывается `utm_content=ege-physics` и т.п.
(на страницах со своим экзаменом его меняет только явный `exam=`);
источник без `utm_source` уходит в тело как `utm_source=<хост>`, `utm_medium=ph`. На `/physics-tutor-online/` и
`/repetitor-po-ekzamenu/` форма появляется только при ph (экзамен, предмет или источник).

Повторный параметр: берётся первый. Всё вне закрытых списков игнорируется.

## err: тип ошибки

Ключи → ярлыки: `calc` вычисления/арифметика · `units` единицы измерения · `formula` не та формула/закон · `condition` неверно понял условие ·
`theory` пробел в теории · `sign` знак/направление · `graph` чтение графика/рисунка · `answer-format` формат ответа ·
`code` ошибка в коде (синтаксис) · `logic` логика алгоритма · `time` не хватило времени · `other` другое.

`parsePh` возвращает `err` (ключ или `""`) и `errLabel`. Работает и без exam/task.
Форма (RU): в текст письма и в «Скопировать текст» добавляется строка «Тип ошибки: <ярлык>» (текст в поле пользователя не меняется),
скрытое поле `err=<ключ>`. В EN-форме строка не добавляется.
Метрика (GoatCounter, через `pdlCta`): `cta-prefill-err-<ключ>` и, если известен экзамен, `cta-prefill-err-<ключ>-<экзамен>[-<предмет>]`; раз на загрузку, при невалидном err хитов нет.

Пример: `/ege-physics/?exam=ege&subject=physics&task=24&err=units&source=physics`.
