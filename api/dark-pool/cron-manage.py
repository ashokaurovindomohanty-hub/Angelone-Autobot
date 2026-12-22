from dark_pool_api import DashboardHandler, handle_cron


class handler(DashboardHandler):
    def do_GET(self):
        return handle_cron(self, "manage")
