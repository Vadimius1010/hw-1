"""Create or update the dashboard and its three charts."""
import json
import os

from sqlalchemy.engine import URL
from superset import db, security_manager
from superset.app import create_app

TITLE = "Каталог персонажей Rick and Morty"
SLUG = "hw3-characters"


def main():
    with create_app().app_context():
        from superset.connectors.sqla.models import SqlaTable, SqlMetric
        from superset.models.core import Database
        from superset.models.dashboard import Dashboard
        from superset.models.slice import Slice

        session = db.session
        admin = security_manager.find_user(username=os.environ["SUPERSET_ADMIN_USERNAME"])
        if not admin:
            raise RuntimeError("Run init.py first")
        database = session.query(Database).filter_by(database_name="HW3 warehouse").one_or_none()
        if database is None:
            database = Database(database_name="HW3 warehouse")
            session.add(database)
        database.sqlalchemy_uri = URL.create(
            "postgresql+psycopg2", "hw3_bi", os.environ["BI_PASSWORD"], "postgres", 5432,
            os.environ["WAREHOUSE_DB"],
        ).render_as_string(hide_password=False)
        session.flush()
        dataset = session.query(SqlaTable).filter_by(
            database_id=database.id, schema="dm", table_name="characters_by_location_status",
        ).one_or_none()
        if dataset is None:
            dataset = SqlaTable(database=database, schema="dm",
                                table_name="characters_by_location_status", owners=[admin])
            session.add(dataset)
            session.flush()
        dataset.fetch_metadata()
        dataset.description = "Одна строка на пару локация × статус."
        for key, label, column in (
            ("characters", "Персонажи, чел.", "character_count"),
            ("appearances", "Появления персонаж–эпизод", "episode_count_sum"),
        ):
            metric = next((m for m in dataset.metrics if m.metric_name == key), None)
            if metric is None:
                metric = SqlMetric(metric_name=key, table=dataset)
                session.add(metric)
            metric.verbose_name, metric.expression, metric.d3format = label, f"SUM({column})", ",.0f"
        session.flush()

        specs = [
            ("Персонажи, чел.", "big_number_total", {"metric": "characters", "y_axis_format": ",.0f"}),
            ("Персонажи по статусам, чел.", "echarts_timeseries_bar",
             {"metrics": ["characters"], "x_axis": "status", "groupby": [],
              "y_axis_title": "Персонажи, чел.", "order_desc": True,
              "show_legend": False, "show_value": True}),
            ("Сравнение локаций", "table",
             {"query_mode": "aggregate", "groupby": ["location_name"],
              "metrics": ["characters", "appearances"], "order_desc": True, "page_length": 10}),
        ]
        charts = []
        for title, viz, options in specs:
            chart = session.query(Slice).filter_by(slice_name=title, datasource_id=dataset.id,
                                                   datasource_type="table").one_or_none()
            if chart is None:
                chart = Slice(slice_name=title, datasource_id=dataset.id,
                              datasource_type="table", owners=[admin])
                session.add(chart)
            chart.viz_type = viz
            chart.params = json.dumps({
                "datasource": f"{dataset.id}__table", "viz_type": viz, "time_range": "No filter",
                "adhoc_filters": [], "row_limit": 1000, **options,
            }, ensure_ascii=False)
            session.flush()
            charts.append(chart)

        layout = {
            "DASHBOARD_VERSION_KEY": "v2",
            "ROOT_ID": {"id": "ROOT_ID", "type": "ROOT", "children": ["GRID_ID"]},
            "GRID_ID": {"id": "GRID_ID", "type": "GRID", "children": ["ROW-1", "ROW-2"],
                        "parents": ["ROOT_ID"]},
            "HEADER_ID": {"id": "HEADER_ID", "type": "HEADER", "meta": {"text": TITLE}},
        }
        for number, row in enumerate((charts[:2], charts[2:]), 1):
            row_id = f"ROW-{number}"
            parents = ["ROOT_ID", "GRID_ID"]
            layout[row_id] = {"id": row_id, "type": "ROW", "parents": parents,
                              "children": [f"CHART-{c.id}" for c in row],
                              "meta": {"background": "BACKGROUND_TRANSPARENT"}}
            for chart in row:
                key = f"CHART-{chart.id}"
                layout[key] = {"id": key, "type": "CHART", "children": [], "parents": [*parents, row_id],
                               "meta": {"chartId": chart.id, "uuid": str(chart.uuid),
                                        "sliceName": chart.slice_name, "width": 6 if number == 1 else 12,
                                        "height": 32 if number == 1 else 48}}
        filters = [{
            "id": "NATIVE_FILTER-location", "name": "Локация", "filterType": "filter_select",
            "targets": [{"datasetId": dataset.id, "column": {"name": "location_name"}}],
            "scope": {"rootPath": ["ROOT_ID"], "excluded": []}, "cascadeParentIds": [],
            "controlValues": {"multiSelect": False, "enableEmptyFilter": False,
                              "defaultToFirstItem": False, "searchAllOptions": False},
            "defaultDataMask": {"extraFormData": {}, "filterState": {}, "ownState": {}},
            "type": "NATIVE_FILTER",
        }]
        dashboard = session.query(Dashboard).filter_by(slug=SLUG).one_or_none()
        if dashboard is None:
            dashboard = Dashboard(slug=SLUG, owners=[admin])
            session.add(dashboard)
        dashboard.dashboard_title, dashboard.published, dashboard.slices = TITLE, True, charts
        dashboard.position_json = json.dumps(layout, ensure_ascii=False)
        dashboard.json_metadata = json.dumps({"native_filter_configuration": filters})
        session.commit()
        print(f"/superset/dashboard/{SLUG}/")


if __name__ == "__main__":
    main()
