"""Business figures for Prometheus, read from the database at each scrape."""

import logging

from crm_common.db import engine
from prometheus_client.core import GaugeMetricFamily
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from .models import STAGES, Deal

log = logging.getLogger("crm")


class DealCollector:
    def describe(self):
        return []  # otherwise registering would query the database

    def collect(self):
        query = select(Deal.stage, func.count(), func.sum(Deal.value)).group_by(Deal.stage)
        try:
            with engine().connect() as connection:
                found = {stage: (n, value) for stage, n, value in connection.execute(query)}
        except SQLAlchemyError as error:
            # No figure rather than a false zero; the other metrics are still served.
            log.warning("deal metrics unavailable: %s", type(error).__name__)
            return
        count = GaugeMetricFamily("crm_deals", "Deals by stage", labels=["stage"])
        value = GaugeMetricFamily("crm_deals_value_tnd", "Deal value by stage", labels=["stage"])
        for stage in STAGES:
            n, total = found.get(stage, (0, 0))
            count.add_metric([stage], n)
            value.add_metric([stage], float(total))
        yield count
        yield value
