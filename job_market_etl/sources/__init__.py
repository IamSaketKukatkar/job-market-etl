from . import arbeitnow, remoteok, remotive

JOB_SOURCES = {
    "remotive": remotive.fetch_listings,
    "arbeitnow": arbeitnow.fetch_listings,
    "remoteok": remoteok.fetch_listings,
}
