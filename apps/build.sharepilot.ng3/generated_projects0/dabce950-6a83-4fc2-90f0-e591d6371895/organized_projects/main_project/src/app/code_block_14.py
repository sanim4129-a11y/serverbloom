# Add this to backend/src/routes/calculation_routes.py for testing purposes
# ONLY enable in test environments!
if os.getenv("FLASK_ENV") == "testing":
    from src.config.db import SessionLocal, Base, engine
    from src.models.calculation_model import Calculation

    @calculation_bp.route("/clear-history-for-tests", methods=["DELETE"])
    def clear_history_for_tests():
        if os.getenv("FLASK_ENV") != "testing":
            return jsonify({"error": "Endpoint only available in testing environment"}), 403
        
        db = SessionLocal()
        try:
            db.query(Calculation).delete()
            db.commit()
            return jsonify({"message": "History cleared"}), 200
        except Exception as e:
            db.rollback()
            return jsonify({"error": f"Failed to clear history: {e}"}), 500
        finally:
            db.close()