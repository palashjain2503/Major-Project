from .core import core_bp
from .fitness import fitness_bp
from .insights import insights_bp
from .mental import mental_bp
from .sleep import sleep_bp


def register_routes(app) -> None:
    app.register_blueprint(core_bp)
    app.register_blueprint(sleep_bp)
    app.register_blueprint(fitness_bp)
    app.register_blueprint(mental_bp)
    app.register_blueprint(insights_bp)
