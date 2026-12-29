"""Календарный план MVP. Python 3.9+, только стандартная библиотека."""
from collections import Counter
import csv
from datetime import date, timedelta
from html import escape
from pathlib import Path
import random
from statistics import median

OUT = Path(__file__).resolve().parent
START = date(2027, 1, 11)
SEED = 52027
TRIALS = 5000
CAP = dict(B=1, F=1, Q=1)
STAGES = ['Основа', 'Доступ', 'Наполнение курсов', 'Прохождение', 'Отчётность', 'Выпуск']
# Этап, название, UC, рабочие дни, состав на каждый день, предшественники.
work = [
    (1,'Границы системы и контракты API','01–14',3,'BFQ',[]),
    (1,'Схема данных и миграции','01–14',9,'B',[1]),
    (1,'Каркас приложения и навигация','01–14',8,'F',[1]),
    (1,'Стенд, сборка и тестовые данные','01–14',9,'Q',[1]),
    (2,'Вход, пользователи и права групп','01–05',14,'B',[2]),
    (2,'Экраны входа и управления группами','01–05',12,'F',[3]),
    (2,'Членство и проверки пересечения прав','04–05',12,'Q',[2,4]),
    (3,'Курсы и хранение материалов','06–07',10,'B',[2]),
    (3,'Редактор текста, видео и вложений','06–07',11,'F',[3]),
    (3,'API генерации и проверка черновиков','09',14,'Q',[4,8]),
    (4,'Правила, сроки и повторы назначений','10–11',15,'B',[5,7,8]),
    (4,'Форма назначения группе','10',9,'F',[6,9]),
    (3,'Хранение тестов и ключей ответов','08',13,'Q',[2,4]),
    (3,'Редактор тестов и отбор вопросов ИИ','08–09',13,'F',[9]),
    (4,'Выдача курса и запись прогресса','12',13,'B',[8,11]),
    (4,'Проверка ответов и история попыток','13',12,'Q',[5,13]),
    (4,'Кабинет сотрудника и прохождение','12–13',11,'F',[6,9,14]),
    (5,'Сводка и просрочки по группе','14',11,'B',[7,15,16]),
    (5,'Экран отчёта и выгрузка','14',8,'F',[6,12]),
    (5,'Шаблон и формирование PDF','14',7,'Q',[4,7,16]),
    (4,'Проверка повторов и смены групп','04, 10–12',5,'BQ',[11,15]),
    (3,'Интеграция редактора и генерации','08–09',4,'FQ',[10,13,14]),
    (6,'Сквозные проверки и исправления','01–14',5,'BFQ',[17,18,19,20,21,22]),
    (6,'Развёртывание и приёмка','01–14',3,'BFQ',[23]),
]
jobs = range(1, len(work)+1)
dur = {i: row[3] for i,row in enumerate(work,1)}
req = {i: Counter(row[4]) for i,row in enumerate(work,1)}
pred = {i:set(row[5]) for i,row in enumerate(work,1)}
succ = {i:{j for j in jobs if i in pred[j]} for i in jobs}
assert all(pred[i] <= set(jobs) and dur[i] > 0 and req[i] and
           all(v <= CAP.get(k,0) for k,v in req[i].items()) for i in jobs)
assert START.weekday() == 0
load = {r:sum(dur[i]*req[i][r] for i in jobs) for r in CAP}
horizon = sum(dur.values())

# Критический путь без ограничений на ресурсы. Правая граница отрезка исключена.
es, ef, ls, lf = {}, {}, {}, {}
while len(ef) < len(work):
    ready = [i for i in jobs if i not in ef and pred[i] <= ef.keys()]
    if not ready:
        raise ValueError('Циклическая зависимость')
    for i in ready:
        es[i] = max((ef[j] for j in pred[i]), default=0)
        ef[i] = es[i] + dur[i]
critical = max(ef.values())
for i in reversed(ef):
    lf[i] = min((ls[j] for j in succ[i]), default=critical)
    ls[i] = lf[i] - dur[i]

def resources(i):
    return sum(req[i].values())

# Все ключи минимизируются. Минус меняет порядок сортировки.
rules = {
    'SLK': lambda i: ls[i]-es[i],
    'FREE': lambda i: min((es[j] for j in succ[i]), default=critical)-ef[i],
    'LST': lambda i: ls[i],
    'LFT': lambda i: lf[i],
    'LSTLFT': lambda i: ls[i]+lf[i],
    'GRPW': lambda i: -sum(dur[j] for j in succ[i]|{i}),
    'LPT': lambda i: -dur[i],
    'MIS': lambda i: -len(succ[i]),
    'GRD': lambda i: -dur[i]*resources(i),
    'GRWC': lambda i: -resources(i),
    'GCRWC': lambda i: -sum(resources(j) for j in succ[i]|{i}),
    'ROT': lambda i: -sum(req[i][k]/CAP[k] for k in CAP)/dur[i],
}

def serial(order):
    """Выбираем готовую работу с наивысшим приоритетом, ищем ранний свободный интервал."""
    left = list(order)
    used = {k:[0]*horizon for k in CAP}
    finish = {}
    while left:
        i = next(j for j in left if pred[j] <= finish.keys())
        left.remove(i)
        t = max((finish[j] for j in pred[i]), default=0)
        while True:
            conflict = next((day for day in range(t,t+dur[i])
                             if any(used[k][day]+v>CAP[k] for k,v in req[i].items())), None)
            if conflict is None:
                break
            t = conflict+1
        finish[i] = t+dur[i]
        for k,v in req[i].items():
            for day in range(t,finish[i]):
                used[k][day] += v
    return finish

def verify(plan):
    assert set(plan)==set(jobs)
    busy = Counter()
    for i,end in plan.items():
        t = end-dur[i]
        assert t >= 0 and all(plan[j] <= t for j in pred[i])
        for day in range(t,end):
            for k,v in req[i].items():
                busy[(day,k)] += v
                assert busy[(day,k)] <= CAP[k]
    assert sum(busy.values()) == sum(load.values())

def calendar(d):
    return START + timedelta(days=(d//5)*7 + d%5)

def fmt(d):
    return calendar(d).strftime('%d.%m.%Y')

def export(name, rows):
    with (OUT/name).open('w', encoding='utf-8-sig', newline='') as f:
        csv.writer(f, delimiter=';').writerows(rows)

def run():
    plans = {k:serial(sorted(jobs,key=key)) for k,key in rules.items()}
    for p in plans.values():
        verify(p)
    rng = random.Random(SEED)
    lengths = []
    for trial in range(1,TRIALS+1):
        p = serial(rng.sample(list(jobs),len(work)))
        days = max(p.values())
        if not lengths or days < best_len:
            best_len = days
            random_name = 'RND-'+str(trial)
            best_random = p
        lengths.append(days)
    plans[random_name] = best_random
    winner = min(plans,key=lambda k:max(plans[k].values()))
    p = plans[winner]
    verify(p)
    starts = {i:p[i]-dur[i] for i in jobs}
    end = max(p.values())
    print('Ресурсы',load,'Критический путь',critical,'Объём',sum(load.values()))
    print({k:max(v.values()) for k,v in plans.items()})
    print('Победитель',winner,end,fmt(end-1),'Случайные',Counter(lengths))
    stages = []
    for sid,stage in enumerate(STAGES,1):
        ix = [i for i in jobs if work[i-1][0]==sid]
        a,b = min(starts[i] for i in ix),max(p[i] for i in ix)
        stages.append([stage,fmt(a),fmt(b-1),b-a,sum(dur[i]*resources(i) for i in ix)*8])
    print(stages)
    rows = []
    for i,(sid,name,uc,d,roles,before) in enumerate(work,1):
        rows.append([f'P{i:02}',STAGES[sid-1],name,'UC'+uc,', '.join(f'P{j:02}' for j in before) or '—',d,
                     *[req[i][k] for k in CAP],d*resources(i)*8,fmt(starts[i]),fmt(p[i]-1)])
    export('plan.csv',[['ID','Этап','Работа','Сценарии','После','Дней','B','F','Q','Чел.-ч','Начало','Конец']]+rows)
    export('priorities.csv',[['ID','ES','EF','LS','LF',*rules]]+
           [[f'P{i:02}',es[i],ef[i],ls[i],lf[i],*[str(round(abs(fn(i)),6)).replace('.',',') for fn in rules.values()]] for i in jobs])
    export('results.csv',[['Правило','Рабочих дней','Конец']]+[[k,max(v.values()),fmt(max(v.values())-1)] for k,v in plans.items()])
    return plans,winner,lengths,stages,rows,starts

def gantt(starts, end):
    width, height = 1340, 1000
    left, top, dy = 482, 142, 32
    unit = (width - 28 - left) / end
    ink = '#111111'
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
             '<title>Календарный план разработки сервиса корпоративного обучения</title>',
             '<desc>В каждой строке указаны исполнители, период работы и число рабочих дней.</desc>',
             '<g font-family="Liberation Serif, Times New Roman, serif">']

    def rect(x, y, w, h, color):
        parts.append(f'<rect x="{x:.2f}" y="{y}" width="{w:.2f}" height="{h}" fill="{color}"/>')

    def label(x, y, s, size=15, color=ink, weight=400, anchor='start'):
        parts.append(f'<text x="{x:.2f}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(s))}</text>')

    rect(0, 0, width, height, 'white')
    label(width/2, 34, 'Календарный план разработки сервиса корпоративного обучения', 23, ink, 700, 'middle')
    hours = format(sum(load.values())*8, ',').replace(',', ' ')
    label(width/2, 61, f'{fmt(0)} – {fmt(end-1)}  ({end} рабочих дней, {hours} чел.-ч)', 17, ink, 400, 'middle')

    rect(28, top-54, width-56, 54, '#e8e8e8')
    for x, name in [(36, 'Код'), (94, 'Работа'), (413, 'Состав')]:
        label(x, top-22, name, 15, ink, 700)
    label((left+width-28)/2, top-35, 'Начало рабочей недели', 15, ink, 700, 'middle')

    # Недельная сетка. Подпись крайней недели заканчивается у правой границы.
    rect(left, top-28, width-28-left, 1, '#666666')
    for day in range(0, end, 5):
        x = left + unit * day
        rect(x, top-28, 1, dy*len(work)+28, '#b8b8b8')
        label(x+unit*min(5, end-day)/2, top-9, fmt(day)[:5], 12, ink, 400, 'middle')
    for k in range(len(work)+1):
        rect(28, top+k*dy, width-56, 1, '#c0c0c0')
    for x in (28, 86, 403, left, width-28):
        rect(x, top-54, 1, dy*len(work)+54, '#555555')
    for y in (top-54, top, top+dy*len(work)):
        rect(28, y, width-56, 1, '#555555')

    for k, (_, name, _, d, roles, _) in enumerate(work):
        y = top + k * dy
        label(36, y+21, f'P{k+1:02}')
        label(94, y+21, name)
        label(442, y+21, roles, 15, ink, 400, 'middle')
        x = left + unit * starts[k+1]
        rect(x, y+5, unit*d, 22, '#303030' if len(roles)>1 else '#626262')
        label(x+unit*d/2, y+21, d, 15, 'white', 700, 'middle')

    label(28, 941, 'B — разработчик серверной части, F — разработчик интерфейса, Q — разработчик полного стека с опытом тестирования.')
    label(28, 968, 'На полосах указана длительность в рабочих днях. Тёмным цветом выделены совместные работы. Субботы и воскресенья пропущены. Праздники не учтены.')
    parts.append('</g></svg>')
    (OUT/'gantt.svg').write_text('\n'.join(parts)+'\n', encoding='utf-8')


def table(header, rows):
    return '\n'.join('| '+' | '.join(map(str,row))+' |' for row in [header,['---']*len(header),*rows])

def report(plans, winner, lengths, stages, rows, starts):
    end = max(plans[winner].values())
    gantt(starts,end)
    lower = max([critical]+[(load[k]+CAP[k]-1)//CAP[k] for k in CAP])
    assert end >= lower
    status = ('План достигает нижней границы, поэтому при заданных ресурсах и длительности работ сократить срок нельзя.'
              if end==lower else 'Достижимость нижней границы не доказана.')
    named = min(max(plans[k].values()) for k in rules)
    criteria = [
        'Общий резерв LS − ES по возрастанию',
        'Свободный резерв до раннего начала ближайшей зависимой работы по возрастанию',
        'Позднее начало LS по возрастанию',
        'Позднее окончание LF по возрастанию',
        'Сумма LS и LF по возрастанию',
        'Суммарная длительность работы и её прямых последователей по убыванию',
        'Длительность работы по убыванию',
        'Число прямых последователей по убыванию',
        'Трудоёмкость в человеко-днях по убыванию',
        'Число исполнителей по убыванию',
        'Общее число исполнителей работы и её прямых последователей по убыванию',
        'Сумма долей занятых ресурсов, делённая на длительность, по убыванию',
        'Лучший из случайных порядков',
    ]
    results = [[key,criterion,max(p.values()),fmt(max(p.values())-1)] for (key,p),criterion in zip(plans.items(),criteria)]
    items = [[r[0],r[2],r[4],r[5],work[i][4],r[9],r[10][:5],r[11][:5]] for i,r in enumerate(rows)]
    trials = format(TRIALS, ',').replace(',', ' ')
    hours = format(sum(load.values())*8, ',').replace(',', ' ')
    md = f"""# Фаза 5. Календарный план разработки

## Цель

Составить план разработки сервиса корпоративного обучения с учётом зависимостей между работами и занятости специалистов. При условном начале {fmt(0)} срок составил **{end} рабочих дней**, дата выпуска — **{fmt(end-1)}**.

## Исходные данные

По [сценариям фазы 3](../phase3/) выделили {len(work)} работы. За основу взяли оценку по UCP — 2 096,84 чел.-ч. После округления до целых человеко-дней получили {sum(load.values())} чел.-дня, или {hours} чел.-ч. Разница с модельной оценкой по сценариям (1 936 чел.-ч) составляет {sum(load.values())*8-1936} чел.-ч. В плане эти часы отвели на настройку среды, интеграцию и приёмку. Длительности отдельных работ заданы для учебной модели.

| Код | Специальность | Человек | Чел.-дни | Чел.-ч |
|---|---|---:|---:|---:|
| B | Разработчик серверной части | 1 | {load['B']} | {load['B']*8} |
| F | Разработчик интерфейса | 1 | {load['F']} | {load['F']*8} |
| Q | Разработчик полного стека с опытом тестирования | 1 | {load['Q']} | {load['Q']*8} |

Рабочая неделя составляет 40 часов, по 8 часов с понедельника по пятницу. Праздники и отпуска не учитывали. Каждый специалист занят на одной работе в течение всего её срока. Например, на совместную проверку P21 требуется пять дней двух специалистов B и Q, то есть 5 × 2 × 8 = 80 чел.-ч.

## Этапы разработки

{table(['Этап','Начало','Окончание','Рабочих дней в интервале','Чел.-ч'],stages)}

Этапы частично совпадают по времени. Например, после согласования формата обмена данными можно создавать экран отчёта на тестовых данных параллельно с серверной частью. Для сквозной проверки P23 нужны результаты всех предшествующих этапов.

![Диаграмма Ганта](gantt.svg)

## Состав и сроки работ

Даты начала и окончания указаны включительно для {START.year} года. Очередную работу можно начать со следующего рабочего дня после завершения всех её предшественников при наличии свободных специалистов. В столбце «Состав» каждая буква обозначает одного человека.

В [фазе 4](../phase4/) номера P01–P09 относятся к учебным задачам по подготовке плана. В таблице ниже нумерация относится к работам по разработке приложения.

{table(['Код','Работа','После','Дней','Состав','Чел.-ч','Начало','Конец'],items)}

## Расчёт расписания

Прямым проходом по графу зависимостей определили раннее начало (ES) и окончание (EF) работ, обратным — позднее начало (LS) и окончание (LF). На этом шаге занятость специалистов не учитывали. День начала проекта имеет номер 0. В расчёте EF и LF обозначают границу после последнего занятого дня.

Для каждого правила упорядочили работы по приоритету. При равном приоритете выбирали меньший номер. Далее применили последовательный алгоритм построения расписания (Serial SGS). Из работ, чьи предшественники уже внесены в план, выбирали первую в списке. Для неё искали ближайший непрерывный интервал, когда свободны все нужные специалисты. Так можно занять и промежуток между уже назначенными работами.

Сравнили 12 правил и {trials} случайных перестановок. Начальное значение генератора случайных чисел — {SEED}. Выбрали план с минимальной продолжительностью. При совпадении сроков оставляли первый вариант.

{table(['Правило','Порядок выбора работ','Рабочих дней','Окончание'],results)}

Медиана сроков при случайном порядке составила {median(lengths):g} дней. Минимальный срок встретился в {lengths.count(min(lengths))} случаях из {trials}. Лучшие стандартные правила дали {named} дня. По варианту {winner} проект заканчивается на {named-end} рабочих дня раньше.

## Проверка и выводы

Длина критического пути без учёта ресурсов составила {critical} рабочих дня. Серверному разработчику требуется {load['B']} дней. Поскольку этот специалист один, нижняя граница срока составляет {lower} дней. {status}

За {end} дней три специалиста могут отработать {end*sum(CAP.values())} чел.-дня. Из них заняты {sum(load.values())}. У разработчика интерфейса и специалиста по тестированию остаётся по одному свободному дню. У серверного разработчика резерва нет. При задержке его работ дату выпуска придётся пересчитать.

Для каждого из 12 правил и выбранного плана проверили полноту списка работ, соблюдение зависимостей, ежедневную загрузку специалистов и суммарную трудоёмкость.

## Материалы

- [Отчёт по фазе 5](phase5-report.pdf), [версия Word](phase5-report.docx)
- [Календарный план с кодами UC и ресурсами](plan.csv)
- [Расчёт приоритетов](priorities.csv)
- [Сравнение правил](results.csv)
- [Диаграмма Ганта](gantt.svg)
- [Программа расчёта](schedule.py)

Для повторного расчёта в папке фазы 5 выполните `python3 schedule.py`. Требуется Python 3.9 или новее. Используется стандартная библиотека. Исходные работы, их длительности, связи и состав исполнителей заданы в начале скрипта. При запуске заново формируются этот файл, три таблицы CSV и диаграмма Ганта. Таблицы CSV сохранены в UTF-8 с BOM, разделитель — точка с запятой.

В программе реализован последовательный алгоритм построения расписания Serial SGS.
"""
    (OUT/'README.md').write_text(md, encoding='utf-8')

if __name__ == '__main__':
    report(*run())
