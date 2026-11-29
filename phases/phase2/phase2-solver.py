"""Фаза 2: оптимизация распределения учебных работ.
Входные данные модельные, требуют подтверждения команды.
Установка: pip install numpy scipy
Запуск: python phase2-solver.py
"""
import numpy as np
from scipy.optimize import milp, Bounds, LinearConstraint

MEMBERS = ['Едрышов', 'Косяков', 'Колодников']
TITLES = ['Границы MVP, группы и акторы', 'Каталог Use Cases', 'Описание сценариев Use Cases', 'Акторы и транзакции UCP', 'Поправки и расчёт UCP', 'Группы данных и перемещения COSMIC', 'Проверка и расчёт COSMIC', 'Коллективная экспертная оценка', 'Агрегация экспертных оценок', 'Сравнение оценок и выводы', 'Подготовка отчёта', 'Проверка и согласование результатов']
ESTIMATES = np.array([[45, 60, 75], [75, 90, 60], [120, 105, 120], [75, 90, 105], [90, 105, 75], [105, 120, 120], [90, 75, 105], [105, 120, 120], [60, 45, 75], [75, 105, 90], [120, 105, 120], [90, 75, 105]])
PREFERENCES = np.array([[5, 3, 4], [5, 4, 3], [4, 5, 3], [3, 5, 4], [3, 5, 4], [3, 4, 5], [2, 4, 5], [4, 3, 5], [4, 3, 5], [5, 4, 3], [5, 3, 4], [3, 5, 4]])

MINUTES = np.median(ESTIMATES, axis=1)
SHARED = [7, 11]  # T08, T12: все участвуют, один координатор
LOWER, LIMIT = 300, 420
n, m = PREFERENCES.shape
shared_minutes = MINUTES[SHARED].sum() / m
individual = MINUTES.copy()
individual[SHARED] = 0

rows, lower, upper = [], [], []
def add(row, lo, hi):
    rows.append(row.ravel())
    lower.append(lo)
    upper.append(hi)

for i in range(n):
    row = np.zeros((n, m))
    row[i, :] = 1
    add(row, 1, 1)
for j in range(m):
    row = np.zeros((n, m))
    row[:, j] = individual
    add(row, LOWER-shared_minutes, LIMIT-shared_minutes)
    row = np.zeros((n, m))
    row[:, j] = 1
    add(row, 2, n)

result = milp(
    -PREFERENCES.astype(float).ravel(),
    integrality=np.ones(n*m),
    bounds=Bounds(0, 1),
    constraints=LinearConstraint(rows, lower, upper),
)
if not result.success:
    raise RuntimeError(result.message)
x = np.rint(result.x).astype(int).reshape(n,m)
loads = individual @ x + shared_minutes
assert np.all(x.sum(axis=1) == 1)
assert np.all(x.sum(axis=0) >= 2)
assert np.all((loads >= LOWER) & (loads <= LIMIT))
assert np.isclose(loads.sum(), MINUTES.sum())
for i, title in enumerate(TITLES):
    print(f"T{i+1:02}: {MEMBERS[x[i].argmax()]} — {title}")
for name, load in zip(MEMBERS, loads):
    print(f"{name}: {load:.0f} мин; резерв {LIMIT-load:.0f} мин")
print("Целевая функция:", int((x*PREFERENCES).sum()))
print("Всего, чел.-мин:", MINUTES.sum())
