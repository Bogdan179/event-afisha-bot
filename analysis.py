import argparse
from pathlib import Path
from urllib.request import urlopen

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

DATA_URL = "https://openml.org/datasets/0004/43388/dataset_43388.pq"
WEEKDAYS = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]


def download_dataset(path: Path) -> None:
    """Скачивает исходный Parquet-файл, если он отсутствует локально."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        with urlopen(DATA_URL, timeout=120) as response:
            path.write_bytes(response.read())


def load_dataset(path: Path) -> pd.DataFrame:
    """Загружает набор Cinema Tickets и преобразует даты."""
    download_dataset(path)
    frame = pd.read_parquet(path)
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    return frame


def clean_dataset(frame: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Удаляет дубликаты, пропуски и физически некорректные наблюдения."""
    raw_rows = len(frame)
    duplicates = int(frame.duplicated().sum())
    missing = int(frame.isna().sum().sum())
    cleaned = frame.drop_duplicates().copy()
    numeric_columns = ["cinema_code", "occu_perc", "capacity", "ticket_price", "tickets_sold"]
    for column in numeric_columns:
        cleaned[column] = pd.to_numeric(cleaned[column], errors="coerce")
    cleaned = cleaned.replace([np.inf, -np.inf], np.nan)
    cleaned = cleaned.dropna(subset=numeric_columns + ["date"])
    valid = (
        (cleaned["capacity"] > 0)
        & cleaned["occu_perc"].between(0, 100)
        & (cleaned["ticket_price"] > 0)
        & (cleaned["tickets_sold"] >= 0)
    )
    cleaned = cleaned.loc[valid].copy()
    cleaned["cinema_code"] = cleaned["cinema_code"].astype(int).astype(str)
    cleaned["weekday"] = cleaned["date"].dt.dayofweek.map(dict(enumerate(WEEKDAYS)))
    cleaning = {
        "raw_rows": raw_rows,
        "duplicates": duplicates,
        "missing_values": missing,
        "removed_rows": raw_rows - len(cleaned),
        "clean_rows": len(cleaned),
    }
    return cleaned, cleaning


def analyse_cinemas(frame: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, float]]:
    """Сравнивает распределения заполняемости кинотеатров критерием Краскела–Уоллиса."""
    counts = frame.groupby("cinema_code").size()
    eligible = counts[counts >= 30].index
    selected = frame[frame["cinema_code"].isin(eligible)]
    summary = selected.groupby("cinema_code")["occu_perc"].agg(["count", "mean", "median", "std"])
    summary = summary.sort_values("mean", ascending=False)
    groups = [group["occu_perc"].to_numpy() for _, group in selected.groupby("cinema_code")]
    statistic, p_value = stats.kruskal(*groups)
    group_count = len(groups)
    epsilon_squared = max(0.0, (statistic - group_count + 1) / (len(selected) - group_count))
    result = {
        "cinemas": group_count,
        "test_rows": len(selected),
        "h_statistic": statistic,
        "p_value": p_value,
        "epsilon_squared": epsilon_squared,
    }
    return summary, result


def build_visualisations(frame: pd.DataFrame, cinema_summary: pd.DataFrame, output: Path) -> None:
    """Строит и сохраняет четыре графика исследования."""
    output.mkdir(parents=True, exist_ok=True)
    plt.style.use("seaborn-v0_8-whitegrid")

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.hist(frame["occu_perc"], bins=30, color="#4472C4", edgecolor="white")
    ax.axvline(frame["occu_perc"].mean(), color="#C00000", linestyle="--", label="Среднее")
    ax.axvline(frame["occu_perc"].median(), color="#70AD47", linestyle="--", label="Медиана")
    ax.set(title="Распределение заполняемости кинотеатров", xlabel="Заполняемость, %", ylabel="Число наблюдений")
    ax.legend()
    fig.tight_layout()
    fig.savefig(output / "01_распределение_заполняемости.png", dpi=160)
    plt.close(fig)

    top = cinema_summary.head(15).sort_values("mean")
    fig, ax = plt.subplots(figsize=(10, 7))
    ax.barh(top.index, top["mean"], color="#5B9BD5")
    ax.set(title="15 кинотеатров с наибольшей средней заполняемостью", xlabel="Средняя заполняемость, %", ylabel="Код кинотеатра")
    fig.tight_layout()
    fig.savefig(output / "02_сравнение_кинотеатров.png", dpi=160)
    plt.close(fig)

    daily = frame.groupby("weekday")["occu_perc"].mean().reindex(WEEKDAYS)
    fig, ax = plt.subplots(figsize=(11, 6))
    ax.bar(daily.index, daily.values, color="#70AD47")
    ax.set(title="Средняя заполняемость по дням недели", xlabel="День недели", ylabel="Средняя заполняемость, %")
    ax.tick_params(axis="x", rotation=30)
    fig.tight_layout()
    fig.savefig(output / "03_заполняемость_по_дням.png", dpi=160)
    plt.close(fig)

    sample = frame.sample(n=min(10000, len(frame)), random_state=42)
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.scatter(sample["ticket_price"], sample["occu_perc"], alpha=0.2, s=12, color="#8064A2")
    ax.set(title="Цена билета и заполняемость", xlabel="Цена билета в единицах набора данных", ylabel="Заполняемость, %")
    fig.tight_layout()
    fig.savefig(output / "04_цена_и_заполняемость.png", dpi=160)
    plt.close(fig)


def write_results(
    frame: pd.DataFrame,
    cleaning: dict[str, int],
    cinema_summary: pd.DataFrame,
    test: dict[str, float],
    output: Path,
) -> str:
    """Сохраняет статистику, таблицы и вывод по гипотезе в текстовый отчёт."""
    correlation, correlation_p = stats.spearmanr(frame["ticket_price"], frame["occu_perc"])
    decision = "отклоняется" if test["p_value"] < 0.05 else "не отклоняется"
    p_text = "< 1e-300" if test["p_value"] == 0 else f"= {test['p_value']:.6g}"
    correlation_p_text = "< 1e-300" if correlation_p == 0 else f"= {correlation_p:.6g}"
    lines = [
        "АНАЛИЗ НАБОРА CINEMA TICKETS",
        f"Источник: {DATA_URL}",
        f"Период: {frame['date'].min().date()} — {frame['date'].max().date()}",
        "",
        "ПОДГОТОВКА ДАННЫХ",
        f"Исходных строк: {cleaning['raw_rows']}",
        f"Дубликатов: {cleaning['duplicates']}",
        f"Пропущенных значений в исходном наборе: {cleaning['missing_values']}",
        f"Удалено строк при очистке: {cleaning['removed_rows']}",
        f"Осталось корректных строк: {cleaning['clean_rows']}",
        f"Кинотеатров после очистки: {frame['cinema_code'].nunique()}",
        f"Фильмов после очистки: {frame['film_code'].nunique()}",
        "",
        "ОПИСАТЕЛЬНАЯ СТАТИСТИКА",
        frame[["occu_perc", "ticket_price", "tickets_sold", "capacity"]].describe().round(3).to_string(),
        "",
        "ПРОВЕРКА ГИПОТЕЗЫ",
        "H0: распределения заполняемости одинаковы во всех сравниваемых кинотеатрах.",
        "H1: распределение заполняемости хотя бы одного кинотеатра отличается.",
        f"Критерий Краскела–Уоллиса: H = {test['h_statistic']:.4f}, p {p_text}.",
        f"Кинотеатров в тесте: {test['cinemas']}; наблюдений: {test['test_rows']}.",
        f"Нулевая гипотеза {decision} при уровне значимости 0,05.",
        f"Размер эффекта epsilon squared = {test['epsilon_squared']:.4f}.",
        "",
        f"Дополнительно: rho Спирмена для цены и заполняемости = {correlation:.4f}, p {correlation_p_text}.",
        "Корреляция не доказывает причинно-следственную связь.",
        "",
        "СРЕДНЯЯ ЗАПОЛНЯЕМОСТЬ ПО ДНЯМ НЕДЕЛИ, %",
        frame.groupby("weekday")["occu_perc"].mean().reindex(WEEKDAYS).round(3).to_string(),
        "",
        "10 КИНОТЕАТРОВ С НАИБОЛЬШЕЙ СРЕДНЕЙ ЗАПОЛНЯЕМОСТЬЮ",
        cinema_summary.head(10).round(3).to_string(),
        "",
        "10 КИНОТЕАТРОВ С НАИМЕНЬШЕЙ СРЕДНЕЙ ЗАПОЛНЯЕМОСТЬЮ",
        cinema_summary.tail(10).round(3).to_string(),
    ]
    text = "\n".join(lines)
    output.mkdir(parents=True, exist_ok=True)
    (output / "результаты_анализа.txt").write_text(text, encoding="utf-8")
    cinema_summary.round(4).to_csv(output / "сводка_по_кинотеатрам.csv", encoding="utf-8-sig")
    frame[["occu_perc", "ticket_price", "tickets_sold", "capacity"]].describe().round(4).to_csv(
        output / "описательная_статистика.csv", encoding="utf-8-sig"
    )
    return text


def main() -> None:
    """Выполняет полный цикл подготовки, анализа и визуализации данных."""
    parser = argparse.ArgumentParser(description="Анализ заполняемости кинотеатров Cinema Tickets")
    parser.add_argument("--data", type=Path, default=Path("data/cinema_tickets.parquet"))
    parser.add_argument("--output", type=Path, default=Path("analysis_results"))
    args = parser.parse_args()
    raw = load_dataset(args.data)
    cleaned, cleaning = clean_dataset(raw)
    cinema_summary, test = analyse_cinemas(cleaned)
    build_visualisations(cleaned, cinema_summary, args.output)
    print(write_results(cleaned, cleaning, cinema_summary, test, args.output))


if __name__ == "__main__":
    main()
