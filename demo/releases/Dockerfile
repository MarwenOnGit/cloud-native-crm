# Two versions of deal-service that sort the list by closing date, for the release demonstration.
#   FIXED=0  0.2.0, forgets that a deal may have no closing date
#   FIXED=1  0.2.1, handles it
FROM crm/deal-service:0.1.0
ARG VERSION FIXED
ENV APP_VERSION=$VERSION
USER root
COPY change.py /tmp/change.py
RUN python /tmp/change.py "$FIXED" && rm /tmp/change.py
USER 10001
