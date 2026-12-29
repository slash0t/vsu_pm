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
    width, height = 1310, 1010
    left, top, dy = 475, 150, 32
    unit = 790 / end
    ink, dim = '#16314B', '#415B73'
    colors = {'B':'#065E75', 'F':'#4F57A5', 'Q':'#07805D', '*':'#B15C11'}
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
             '<title>График разработки MVP по рабочим дням</title>',
             '<desc>Каждая полоса показывает занятость всех указанных в строке специалистов.</desc>',
             '<g font-family="DejaVu Sans, Arial, sans-serif">']
    def rect(x,y,w,h,color,r=0):
        parts.append(f'<rect x="{x:.2f}" y="{y}" width="{w:.2f}" height="{h}" rx="{r}" fill="{color}"/>')
    def label(x,y,s,size=13,color=ink,weight=400,anchor='start'):
        parts.append(f'<text x="{x:.2f}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(s))}</text>')
    rect(0,0,width,height,'white')
    label(25,41,'План разработки MVP',26,ink,700)
    label(1265,41,f'{fmt(0)} – {fmt(end-1)}',19,ink,600,'end')
    label(25,74,f'{end} рабочих дней   /   {len(work)} работы   /   {sum(load.values())*8} чел.-ч',15,dim)
    for k,i in enumerate(jobs):
        if k%2 == 0:
            rect(22,top+k*dy,1252,dy,'#F1F5F9')
    for day in range(0,end,5):
        x = left+unit*day
        rect(x,top-5,1,dy*len(work)+5,'#CCDAE4')
        label(x-3,135,fmt(day)[:5],11,dim)
    for x,s in [(30,'Код'),(83,'Работа'),(402,'Состав'),(left,'Понедельник каждой недели')]:
        label(x,110,s,13,ink,700)
    for k,(sid,name,uc,d,roles,before) in enumerate(work):
        i=k+1
        y = top+k*dy
        label(30,y+21,f'P{i:02}',13,dim,600)
        label(83,y+21,name)
        label(404,y+21,roles,13,ink,600)
        x=left+unit*starts[i]
        rect(x,y+5,unit*d,22,colors.get(roles,colors['*']),4)
        label(x+unit*d/2,y+20,d,12,'white',600,'middle')
    for x,key,t in [(26,'B','B • Сервер'),(227,'F','F • Интерфейс'),(443,'Q','Q • Полный стек и тесты'),(746,'*','Совместная работа')]:
        rect(x,943,16,16,colors[key],3)
        label(x+25,957,t,14)
    label(25,988,'Число на полосе — длительность в рабочих днях. Субботы и воскресенья пропущены. Праздники не учитываются.',13,dim)
    parts.append('</g></svg>')
    (OUT/'gantt.svg').write_text('\n'.join(parts)+'\n',encoding='utf-8')

def table(header, rows):
    return '\n'.join('| '+' | '.join(map(str,row))+' |' for row in [header,['---']*len(header),*rows])

def report(plans, winner, lengths, stages, rows, starts):
    end = max(plans[winner].values())
    gantt(starts,end)
    lower = max([critical]+[(load[k]+CAP[k]-1)//CAP[k] for k in CAP])
    assert end >= lower
    status = ('План достигает нижней границы, поэтому для заданных ресурсов и длительностей более короткий срок невозможен.'
              if end==lower else 'Достижимость нижней границы не доказана.')
    named = min(max(plans[k].values()) for k in rules)
    criteria = ['Меньше общий резерв LS − ES','Меньше свободный резерв до старта первого преемника',
                'Раньше позднее начало','Раньше позднее окончание','Меньше сумма LS и LF',
                'Больше сумма длительностей работы и прямых преемников','Дольше работа',
                'Больше прямых преемников','Больше произведение дней на численность',
                'Больше численность команды задачи','Больше сумма численностей по задаче и прямым преемникам',
                'Больше сумма долей занятых ресурсов, делённая на длительность','Лучшая случайная перестановка']
    results = [[key,criterion,max(p.values()),fmt(max(p.values())-1)] for (key,p),criterion in zip(plans.items(),criteria)]
    items = [[r[0],r[2],r[4],r[5],work[i][4],r[9],r[10][:5],r[11][:5]] for i,r in enumerate(rows)]
    md = f"""# Фаза 5 — Календарный план разработки

Сервис корпоративного обучения можно выпустить **{fmt(end-1)}** при условном старте **{fmt(0)}**. Лучшее расписание занимает **{end} рабочих дней**, или {end//5} полных недель и ещё {end%5} рабочих дня. В прогнозе нет запаса на болезни, праздники и изменение требований.

В [фазе 4](../phase4/) оцениваем срок выполнения учебных заданий. Здесь планируем создание самого приложения.

## Исходные данные

Мы взяли границы MVP из [фазы 3](../phase3/) и распределили объём по {len(work)} работам. Оценка по UCP даёт 2 096,84 чел.-ч. После округления до ближайшего целого человеко-дня получаем {sum(load.values())} чел.-дня, или {sum(load.values())*8} чел.-ч. Это на {sum(load.values())*8-1936} чел.-ч больше модельной суммы по функциям (1 936 чел.-ч). Разницу рассматриваем как объём общепроектной настройки, интеграции и приёмки. Эти часы уже включены в план. Длительности отдельных работ заданы для учебной модели.

| Код | Специальность | Доступно | Чел.-дни | Чел.-ч |
|---|---|---:|---:|---:|
| B | Разработчик серверной части | 1 | {load['B']} | {load['B']*8} |
| F | Разработчик интерфейса | 1 | {load['F']} | {load['F']*8} |
| Q | Разработчик полного стека с опытом тестирования | 1 | {load['Q']} | {load['Q']*8} |

Каждый работает по восемь часов с понедельника по пятницу. Учитываем только выходные, без поправок на производственный календарь. Работа занимает указанных специалистов на всю длительность без перерывов в рабочие дни. Освободившийся сотрудник доступен для следующих задач. Например, пять дней совместной работы B и Q дают 5 × 2 × 8 = 80 чел.-ч.

## Этапы

{table(['Этап','Начало','Окончание','Рабочих дней в интервале','Чел.-ч'],stages)}

Этапы группируют связанные работы. Интервалы перекрываются, поэтому их длительности нельзя складывать. После согласования контракта API интерфейс и шаблон отчёта можно готовить на тестовых данных параллельно с серверной логикой. Сквозная проверка P23 требует готовности всех ветвей.

![График работ](gantt.svg)

## Календарь работ

Показаны даты {START.year} года включительно. Работу можно начать на следующий рабочий день после завершения всех предшественников, если свободны нужные специалисты. Каждая буква в составе обозначает одного человека. В [plan.csv](plan.csv) есть также этапы, коды UC и отдельные колонки B, F, Q.

{table(['ID','Работа','После','Дни','Состав','Чел.-ч','С','По'],items)}

## Как искали расписание

1. Вычисляем ранние ES, EF и поздние LS, LF сроки прямым и обратным проходами по графу без ограничений на численность. В расчёте день 0 соответствует дате старта, правая граница интервала исключена. В таблице и на графике окончание соответствует последнему занятому дню.
2. Для каждого правила сортируем работы по приоритету. При равенстве берём меньший номер. Последовательный алгоритм построения расписания (Serial SGS) выбирает первую работу, чьи предшественники уже размещены. Ищем ранний непрерывный интервал со свободными специалистами на каждый рабочий день. Допускаем заполнение свободных промежутков между ранее размещёнными работами.
3. Сравниваем 12 правил и {TRIALS} случайных перестановок с начальным значением генератора {SEED}. Цель — минимум рабочего дня завершения последней задачи. При равных сроках оставляем первый найденный вариант.

{table(['Правило','Приоритет','Дней','Финиш'],results)}

Медиана случайных решений — {median(lengths):g} дней. Лучший результат дали {lengths.count(min(lengths))} перестановки из {TRIALS}. Лучшее из 12 стандартных правил даёт {named} дня. Выбран вариант **{winner}**, выигрыш относительно лучшего стандартного правила составляет {named-end} рабочих дня.

## Проверка и вывод

Критический путь по связям занимает {critical} рабочих дня. Серверному разработчику требуется {load['B']} дней, поэтому ограничение по ресурсам сильнее. Нижняя граница — {lower} дней. {status} При доступной ёмкости {end*sum(CAP.values())} чел.-дня заняты {sum(load.values())}. Свободное время отдельных специалистов не образует общего резерва для проекта. При переносе серверной задачи дату выпуска придётся пересчитать.

Для каждого стандартного решения и победителя программа повторно проверяет наличие всех задач, соблюдение зависимостей, ежедневное ограничение по каждой специальности и сумму трудозатрат.

## Воспроизведение

В предоставленном наборе материалов не было исходного кода планировщика из задания. Для расчёта использована собственная реализация Serial SGS на Python со стандартной библиотекой. В подготовке кода использовалась языковая модель.

Из каталога фазы запустите `python3 schedule.py` (Python 3.9 или новее). Запуск пересоздаёт этот README, [календарь](plan.csv), [приоритеты](priorities.csv), [сравнение правил](results.csv) и [диаграмму](gantt.svg). Входные работы, связи и состав находятся в начале [скрипта](schedule.py). Таблицы CSV сохранены в UTF-8 с BOM, разделитель — точка с запятой.
"""
    (OUT/'README.md').write_text(md, encoding='utf-8')

if __name__ == '__main__':
    report(*run())
