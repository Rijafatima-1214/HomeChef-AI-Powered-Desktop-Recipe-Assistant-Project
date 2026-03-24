#!/usr/bin/env python3
"""
Meal Plan Widget for HomeChef
Displays weekly meal plan with generation and management capabilities
"""

from PyQt5 import QtWidgets, QtCore, QtGui
from db import Database
from gpt_client import GPTClient
import datetime

class MealItemWidget(QtWidgets.QWidget):
    """Widget for displaying a single meal in the plan"""
    mealClicked = QtCore.pyqtSignal(int, str, int)  # day, meal_type, item_id
    replaceRequested = QtCore.pyqtSignal(int, str, int)  # day, meal_type, item_id

    def __init__(self, day, meal_type, meal_data=None, parent=None):
        super().__init__(parent)
        self.day = day
        self.meal_type = meal_type
        self.meal_data = meal_data
        self.item_id = meal_data.get("id") if meal_data else None
        self.setFixedHeight(80)
        self.setAutoFillBackground(True)
        self.setup_ui()
        self.setCursor(QtCore.Qt.PointingHandCursor)

    def setup_ui(self):
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(2)

        self.title_label = QtWidgets.QLabel()
        self.title_label.setWordWrap(True)
        self.title_label.setAlignment(QtCore.Qt.AlignCenter)

        self.info_label = QtWidgets.QLabel()
        self.info_label.setAlignment(QtCore.Qt.AlignCenter)
        self.info_label.setStyleSheet("font-size: 10px; color: #666;")

        layout.addWidget(self.title_label)
        layout.addWidget(self.info_label)

        # Add replace button
        self.replace_btn = QtWidgets.QPushButton("↻")
        self.replace_btn.setFixedSize(24, 24)
        self.replace_btn.hide()
        self.replace_btn.clicked.connect(self.on_replace_clicked)

        # Create a layout for the button
        btn_layout = QtWidgets.QHBoxLayout()
        btn_layout.addStretch()
        btn_layout.addWidget(self.replace_btn)
        layout.addLayout(btn_layout)

        self.update_display()

    def update_display(self):
        if self.meal_data and self.meal_data.get("recipe"):
            recipe = self.meal_data["recipe"]
            self.title_label.setText(recipe["title"])
            time_text = f"{recipe['time']} min" if recipe['time'] > 0 else ""
            self.info_label.setText(f"{recipe['difficulty']} | {time_text}")
            self.setStyleSheet("""
                MealItemWidget {
                    background-color: #e8f5e9;
                    border: 1px solid #81c784;
                    border-radius: 4px;
                }
                MealItemWidget:hover {
                    background-color: #c8e6c9;
                }
            """)
        else:
            self.title_label.setText(f"+ Add {self.meal_type}")
            self.info_label.setText("")
            self.setStyleSheet("""
                MealItemWidget {
                    background-color: #f5f5f5;
                    border: 1px dashed #bdbdbd;
                    border-radius: 4px;
                }
                MealItemWidget:hover {
                    background-color: #eeeeee;
                }
            """)

    def enterEvent(self, event):
        if self.meal_data:
            self.replace_btn.show()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.replace_btn.hide()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self.mealClicked.emit(self.day, self.meal_type, self.item_id)
        super().mousePressEvent(event)

    def on_replace_clicked(self):
        self.replaceRequested.emit(self.day, self.meal_type, self.item_id)


class DayColumnWidget(QtWidgets.QWidget):
    """Widget for displaying a single day's meals"""
    mealClicked = QtCore.pyqtSignal(int, str, int)
    replaceRequested = QtCore.pyqtSignal(int, str, int)

    def __init__(self, day, day_name, parent=None):
        super().__init__(parent)
        self.day = day
        self.day_name = day_name
        self.meal_widgets = {}
        self.setup_ui()

    def setup_ui(self):
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(4)

        # Day header
        header = QtWidgets.QLabel(self.day_name)
        header.setAlignment(QtCore.Qt.AlignCenter)
        header.setStyleSheet("""
            font-weight: bold;
            font-size: 14px;
            padding: 5px;
            background-color: #2196f3;
            color: white;
            border-radius: 4px;
        """)
        header.setFixedHeight(30)
        layout.addWidget(header)

        # Meal slots
        for meal_type in ["Breakfast", "Lunch", "Dinner"]:
            meal_widget = MealItemWidget(self.day, meal_type)
            meal_widget.mealClicked.connect(self.mealClicked)
            meal_widget.replaceRequested.connect(self.replaceRequested)
            self.meal_widgets[meal_type] = meal_widget
            layout.addWidget(meal_widget)

        layout.addStretch()

    def update_meal(self, meal_type, meal_data):
        if meal_type in self.meal_widgets:
            self.meal_widgets[meal_type].meal_data = meal_data
            self.meal_widgets[meal_type].item_id = meal_data.get("id") if meal_data else None
            self.meal_widgets[meal_type].update_display()


class MealPlanPreferencesDialog(QtWidgets.QDialog):
    """Dialog for setting meal plan generation preferences"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Generate Meal Plan")
        self.setModal(True)
        self.setup_ui()

    def setup_ui(self):
        layout = QtWidgets.QVBoxLayout(self)

        # Diet type
        layout.addWidget(QtWidgets.QLabel("Diet Type:"))
        self.diet_combo = QtWidgets.QComboBox()
        self.diet_combo.addItems(["Any", "Vegetarian", "Vegan", "Mediterranean", "Low-Carb"])
        layout.addWidget(self.diet_combo)

        # Time preference
        layout.addWidget(QtWidgets.QLabel("Maximum Cooking Time per Meal (minutes):"))
        self.time_spin = QtWidgets.QSpinBox()
        self.time_spin.setRange(10, 120)
        self.time_spin.setValue(30)
        layout.addWidget(self.time_spin)

        # Difficulty
        layout.addWidget(QtWidgets.QLabel("Difficulty Preference:"))
        self.difficulty_combo = QtWidgets.QComboBox()
        self.difficulty_combo.addItems(["Any", "Easy", "Medium", "Hard"])
        layout.addWidget(self.difficulty_combo)

        # Excluded ingredients
        layout.addWidget(QtWidgets.QLabel("Excluded Ingredients (comma separated):"))
        self.excluded_input = QtWidgets.QLineEdit()
        self.excluded_input.setPlaceholderText("e.g., nuts, shellfish, dairy")
        layout.addWidget(self.excluded_input)

        # Buttons
        btn_box = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )
        btn_box.accepted.connect(self.accept)
        btn_box.rejected.connect(self.reject)
        layout.addWidget(btn_box)

    def get_preferences(self):
        return {
            "diet_type": self.diet_combo.currentText(),
            "max_time": self.time_spin.value(),
            "difficulty": self.difficulty_combo.currentText(),
            "excluded": [i.strip() for i in self.excluded_input.text().split(",") if i.strip()]
        }


class MealPlanWidget(QtWidgets.QWidget):
    """Main widget for weekly meal planning"""
    def __init__(self, db: Database, gpt: GPTClient, parent=None):
        super().__init__(parent)
        self.db = db
        self.gpt = gpt
        self.current_plan_id = None
        self.day_columns = []
        self.days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        self.setup_ui()
        self.load_latest_plan()

    def setup_ui(self):
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(10)

        # Top toolbar
        toolbar = QtWidgets.QHBoxLayout()

        self.generate_btn = QtWidgets.QPushButton("🎲 Generate Smart Plan")
        self.generate_btn.setStyleSheet("""
            QPushButton {
                background-color: #4caf50;
                color: white;
                font-weight: bold;
                padding: 8px 16px;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
        """)
        self.generate_btn.clicked.connect(self.generate_meal_plan)
        toolbar.addWidget(self.generate_btn)

        self.clear_btn = QtWidgets.QPushButton("Clear Plan")
        self.clear_btn.clicked.connect(self.clear_plan)
        toolbar.addWidget(self.clear_btn)

        self.shopping_btn = QtWidgets.QPushButton("🛒 Generate Shopping List")
        self.shopping_btn.clicked.connect(self.generate_shopping_list)
        toolbar.addWidget(self.shopping_btn)

        self.nutrition_btn = QtWidgets.QPushButton("📊 Nutrition Assessment")
        self.nutrition_btn.clicked.connect(self.assess_nutrition)
        toolbar.addWidget(self.nutrition_btn)

        toolbar.addStretch()
        main_layout.addLayout(toolbar)

        # Scroll area for the plan grid
        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_content = QtWidgets.QWidget()
        scroll_layout = QtWidgets.QHBoxLayout(scroll_content)
        scroll_layout.setContentsMargins(0, 0, 0, 0)
        scroll_layout.setSpacing(4)

        # Create day columns
        for i, day_name in enumerate(self.days, 1):
            day_column = DayColumnWidget(i, day_name)
            day_column.mealClicked.connect(self.on_meal_clicked)
            day_column.replaceRequested.connect(self.on_replace_meal)
            self.day_columns.append(day_column)
            scroll_layout.addWidget(day_column)

        scroll.setWidget(scroll_content)
        main_layout.addWidget(scroll)

    def load_latest_plan(self):
        """Load the most recent meal plan"""
        plan = self.db.get_latest_meal_plan()
        if plan:
            self.current_plan_id = plan["id"]
            self.load_plan_items()
        else:
            # Create empty plan
            self.current_plan_id = self.db.create_meal_plan()

    def load_plan_items(self):
        """Load and display all meal items for current plan"""
        if not self.current_plan_id:
            return

        items = self.db.get_meal_plan_items(self.current_plan_id)
        meal_map = {}
        for item in items:
            key = (item["day"], item["meal_type"])
            meal_map[key] = item

        # Update all day columns
        for day_col in self.day_columns:
            for meal_type in ["Breakfast", "Lunch", "Dinner"]:
                key = (day_col.day, meal_type)
                meal_data = meal_map.get(key)
                day_col.update_meal(meal_type, meal_data)

    def generate_meal_plan(self):
        """Generate a smart meal plan based on user preferences"""
        dialog = MealPlanPreferencesDialog(self)
        if dialog.exec_() != QtWidgets.QDialog.Accepted:
            return

        preferences = dialog.get_preferences()

        # Show loading message
        progress = QtWidgets.QProgressDialog("Generating your meal plan with AI...", "Cancel", 0, 0, self)
        progress.setWindowModality(QtCore.Qt.WindowModal)
        progress.show()
        QtWidgets.QApplication.processEvents()

        # Get all recipes from database
        all_recipes = self.db.get_all_recipes()

        # Filter recipes based on preferences
        filtered = self.filter_recipes(all_recipes, preferences)

        # Use GPT to generate intelligent meal plan
        gpt_response = self.gpt.generate_meal_plan(preferences, filtered)

        # Parse GPT response
        import json
        try:
            # Clean up response in case there's extra text
            if "{" in gpt_response:
                json_str = gpt_response[gpt_response.find("{"):gpt_response.rfind("}")+1]
                meal_plan_data = json.loads(json_str)
            else:
                meal_plan_data = json.loads(gpt_response)
        except json.JSONDecodeError:
            # Fallback to random generation
            meal_plan_data = self._generate_fallback_plan(filtered)

        # Create new plan
        self.current_plan_id = self.db.create_meal_plan(preferences=preferences)

        # Create a recipe title to ID mapping
        recipe_map = {r["title"]: r["id"] for r in all_recipes}

        # Save meal plan to database
        if "days" in meal_plan_data:
            for day_data in meal_plan_data["days"]:
                day = day_data.get("day", 1)
                meals = day_data.get("meals", {})
                for meal_type, recipe_title in meals.items():
                    recipe_id = recipe_map.get(recipe_title)
                    if recipe_id:
                        self.db.add_meal_to_plan(
                            self.current_plan_id,
                            day,
                            meal_type,
                            recipe_id=recipe_id
                        )
                    else:
                        # If recipe not found, add as custom
                        self.db.add_meal_to_plan(
                            self.current_plan_id,
                            day,
                            meal_type,
                            custom_recipe=recipe_title
                        )

        progress.close()
        self.load_plan_items()
        QtWidgets.QMessageBox.information(self, "Success", "AI-powered meal plan generated successfully!")

    def _generate_fallback_plan(self, recipes):
        """Generate a fallback plan when GPT is not available"""
        import random
        meal_plan = {"days": []}
        meal_types = ["Breakfast", "Lunch", "Dinner"]

        for day in range(1, 8):
            day_meals = {}
            for meal_type in meal_types:
                if recipes:
                    day_meals[meal_type] = random.choice(recipes)['title']
                else:
                    day_meals[meal_type] = f"{meal_type} Option"
            meal_plan["days"].append({"day": day, "meals": day_meals})

        return meal_plan

    def filter_recipes(self, recipes, preferences):
        """Filter recipes based on user preferences"""
        filtered = []
        for recipe in recipes:
            # Check time constraint
            if preferences["max_time"] > 0 and recipe["time"] > preferences["max_time"]:
                continue

            # Check difficulty
            if preferences["difficulty"] != "Any" and recipe["difficulty"] != preferences["difficulty"]:
                continue

            # Check excluded ingredients
            excluded = preferences.get("excluded", [])
            recipe_ingredients = [i.lower() for i in recipe["ingredients"]]
            has_excluded = any(excl.lower() in ing for ing in recipe_ingredients for excl in excluded)
            if has_excluded:
                continue

            filtered.append(recipe)

        return filtered if filtered else recipes  # Fallback to all recipes if none match

    def clear_plan(self):
        """Clear all meals from current plan"""
        if not self.current_plan_id:
            return

        confirm = QtWidgets.QMessageBox.question(
            self, "Confirm Clear",
            "Are you sure you want to clear the current meal plan?",
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No
        )
        if confirm == QtWidgets.QMessageBox.Yes:
            self.db.clear_meal_plan_items(self.current_plan_id)
            self.load_plan_items()

    def on_meal_clicked(self, day, meal_type, item_id):
        """Handle meal slot click - allow adding/editing meals"""
        # Get all recipes for selection dialog
        recipes = self.db.get_all_recipes()
        recipe_titles = [r["title"] for r in recipes]

        dialog = QtWidgets.QDialog(self)
        dialog.setWindowTitle(f"Select Recipe for {self.days[day-1]} {meal_type}")
        layout = QtWidgets.QVBoxLayout(dialog)

        list_widget = QtWidgets.QListWidget()
        list_widget.addItems(recipe_titles)
        layout.addWidget(list_widget)

        # Add custom recipe option
        custom_layout = QtWidgets.QHBoxLayout()
        self.custom_recipe_input = QtWidgets.QLineEdit()
        self.custom_recipe_input.setPlaceholderText("Or enter custom meal...")
        custom_layout.addWidget(self.custom_recipe_input)
        layout.addLayout(custom_layout)

        btn_box = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )
        btn_box.accepted.connect(dialog.accept)
        btn_box.rejected.connect(dialog.reject)
        layout.addWidget(btn_box)

        if dialog.exec_() == QtWidgets.QDialog.Accepted:
            custom_text = self.custom_recipe_input.text().strip()
            if custom_text:
                # Add custom recipe
                self.db.add_meal_to_plan(
                    self.current_plan_id,
                    day,
                    meal_type,
                    custom_recipe=custom_text
                )
            elif list_widget.currentRow() >= 0:
                selected_recipe = recipes[list_widget.currentRow()]
                # Remove existing meal if any
                if item_id:
                    self.db.remove_meal_from_plan(item_id)
                # Add new meal
                self.db.add_meal_to_plan(
                    self.current_plan_id,
                    day,
                    meal_type,
                    recipe_id=selected_recipe["id"]
                )
            self.load_plan_items()

    def on_replace_meal(self, day, meal_type, item_id):
        """Replace a meal with another random recipe"""
        if not item_id:
            return

        # Get all recipes except the current one
        all_recipes = self.db.get_all_recipes()

        # Find current recipe ID
        items = self.db.get_meal_plan_items(self.current_plan_id)
        current_recipe_id = None
        for item in items:
            if item["id"] == item_id:
                current_recipe_id = item["recipe_id"]
                break

        # Filter out current recipe
        filtered = [r for r in all_recipes if r["id"] != current_recipe_id]
        if not filtered:
            filtered = all_recipes

        import random
        new_recipe = random.choice(filtered)

        self.db.update_meal_in_plan(item_id, recipe_id=new_recipe["id"])
        self.load_plan_items()

    def generate_shopping_list(self):
        """Generate consolidated shopping list from meal plan"""
        if not self.current_plan_id:
            QtWidgets.QMessageBox.warning(self, "Warning", "No meal plan found!")
            return

        ingredients = self.db.get_meal_plan_ingredients(self.current_plan_id)
        if not ingredients:
            QtWidgets.QMessageBox.information(self, "Info", "No ingredients found in the meal plan.")
            return

        # Check pantry items
        pantry_items = [p.lower() for p in self.db.get_pantry_items()]
        need_to_buy = []
        already_have = []

        for ing in ingredients:
            low_ing = ing.lower()
            if any(low_ing in p for p in pantry_items):
                already_have.append(ing)
            else:
                need_to_buy.append(ing)

        # Show dialog
        dialog = QtWidgets.QDialog(self)
        dialog.setWindowTitle("Consolidated Shopping List")
        dialog.resize(400, 500)
        layout = QtWidgets.QVBoxLayout(dialog)

        # Need to buy section
        layout.addWidget(QtWidgets.QLabel("<b>Need to Buy:</b>"))
        buy_list = QtWidgets.QListWidget()
        buy_list.addItems(sorted(need_to_buy))
        layout.addWidget(buy_list)

        # Already have section
        if already_have:
            layout.addWidget(QtWidgets.QLabel("<b>Already in Pantry:</b>"))
            have_list = QtWidgets.QListWidget()
            have_list.addItems(sorted(already_have))
            layout.addWidget(have_list)

        # Add to grocery list button
        add_btn = QtWidgets.QPushButton("Add All to Grocery List")
        add_btn.clicked.connect(lambda: self.add_to_grocery_list(need_to_buy, dialog))
        layout.addWidget(add_btn)

        dialog.exec_()

    def add_to_grocery_list(self, items, dialog):
        """Add items to grocery list"""
        for item in items:
            self.db.add_grocery_item(item)
        dialog.close()
        QtWidgets.QMessageBox.information(self, "Success", f"Added {len(items)} items to grocery list!")

    def assess_nutrition(self):
        """Assess nutritional balance of the meal plan"""
        if not self.current_plan_id:
            QtWidgets.QMessageBox.warning(self, "Warning", "No meal plan found!")
            return

        items = self.db.get_meal_plan_items(self.current_plan_id)
        if not items:
            QtWidgets.QMessageBox.information(self, "Info", "No meals in the current plan.")
            return

        # Collect all ingredients for analysis
        all_ingredients = []
        recipe_titles = []
        for item in items:
            if item.get("recipe"):
                all_ingredients.extend(item["recipe"]["ingredients"])
                recipe_titles.append(item["recipe"]["title"])

        # Simple nutrition assessment based on ingredient categories
        categories = {
            "Protein": ["chicken", "beef", "fish", "egg", "tofu", "beans", "lentils", "meat", "pork", "turkey", "shrimp"],
            "Vegetables": ["tomato", "carrot", "broccoli", "spinach", "pepper", "onion", "garlic", "vegetable", "lettuce", "cabbage"],
            "Grains/Carbs": ["pasta", "rice", "bread", "flour", "noodle", "potato", "oats", "quinoa"],
            "Fruits": ["apple", "banana", "orange", "fruit", "berry"],
            "Dairy": ["milk", "cheese", "yogurt", "butter", "cream"],
            "Healthy Fats": ["olive oil", "oil", "avocado", "nut", "seed"]
        }

        category_counts = {cat: 0 for cat in categories}

        for ing in all_ingredients:
            low_ing = ing.lower()
            for cat, keywords in categories.items():
                if any(kw in low_ing for kw in keywords):
                    category_counts[cat] += 1
                    break

        # Generate assessment
        total = sum(category_counts.values())
        assessment = []
        assessment.append("📊 Nutritional Balance Assessment\n")

        for cat, count in category_counts.items():
            percentage = (count / total * 100) if total > 0 else 0
            assessment.append(f"{cat}: {percentage:.0f}% ({count} items)")

        assessment.append("\n💡 Recommendations:")

        if category_counts["Protein"] < 5:
            assessment.append("• Consider adding more protein sources (beans, eggs, meat)")
        if category_counts["Vegetables"] < 10:
            assessment.append("• Add more vegetables to increase fiber and vitamin intake")
        if category_counts["Grains/Carbs"] > category_counts["Vegetables"] * 2:
            assessment.append("• Balance carb intake with more vegetables")
        if category_counts["Fruits"] < 3:
            assessment.append("• Consider adding fruits for natural sugars and vitamins")

        if len(assessment) == 2:
            assessment.append("• Your meal plan looks nutritionally balanced!")

        # Show in dialog
        dialog = QtWidgets.QDialog(self)
        dialog.setWindowTitle("Nutrition Assessment")
        layout = QtWidgets.QVBoxLayout(dialog)

        text = QtWidgets.QTextEdit()
        text.setReadOnly(True)
        text.setPlainText("\n".join(assessment))
        layout.addWidget(text)

        btn = QtWidgets.QPushButton("Close")
        btn.clicked.connect(dialog.close)
        layout.addWidget(btn)

        dialog.exec_()