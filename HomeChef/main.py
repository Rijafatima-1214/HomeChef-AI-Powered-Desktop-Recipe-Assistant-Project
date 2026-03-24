#!/usr/bin/env python3
"""
HomeChef — main PyQt5 application
Simple, beginner-friendly implementation.
"""

import sys, os, json
from datetime import datetime, timedelta
from PyQt5 import QtWidgets, QtCore, QtGui
from PyQt5.QtCore import Qt
from db import Database
from gpt_client import GPTClient

DB_PATH = os.path.join(os.path.dirname(__file__), "homechef.db")

class MainWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("HomeChef — AI Recipe Assistant")
        self.resize(1000, 600)

        # Database and GPT client
        self.db = Database(DB_PATH)
        self.db.init_db()  # create tables and seed if needed
        self.gpt = GPTClient()

        # Layouts
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        hbox = QtWidgets.QHBoxLayout(central)

        # Left: Recipe list and controls
        left_v = QtWidgets.QVBoxLayout()
        self.recipe_list = QtWidgets.QListWidget()
        self.recipe_list.itemClicked.connect(self.on_recipe_selected)
        left_v.addWidget(QtWidgets.QLabel("Recipes"))
        left_v.addWidget(self.recipe_list)

        ing_search_h = QtWidgets.QHBoxLayout()
        self.ing_input = QtWidgets.QLineEdit()
        self.ing_input.setPlaceholderText("Enter available ingredients (comma separated)...")
        self.find_btn = QtWidgets.QPushButton("Find Recipes")
        self.find_btn.clicked.connect(self.find_recipes)
        ing_search_h.addWidget(self.ing_input)
        ing_search_h.addWidget(self.find_btn)
        left_v.addLayout(ing_search_h)

        pantry_g_h = QtWidgets.QHBoxLayout()
        self.pantry_btn = QtWidgets.QPushButton("Manage Pantry")
        self.pantry_btn.clicked.connect(self.manage_pantry)
        self.grocery_btn = QtWidgets.QPushButton("Grocery List")
        self.grocery_btn.clicked.connect(self.show_grocery)
        pantry_g_h.addWidget(self.pantry_btn)
        pantry_g_h.addWidget(self.grocery_btn)
        left_v.addLayout(pantry_g_h)

        self.meal_plan_btn = QtWidgets.QPushButton("Meal Planner")
        self.meal_plan_btn.clicked.connect(self.show_meal_planner)
        left_v.addWidget(self.meal_plan_btn)

        hbox.addLayout(left_v, 2)

        # Middle: Recipe details and cook controls (using stacked widget)
        self.mid_stack = QtWidgets.QStackedWidget()
        
        # Page 1: Recipe details
        recipe_page = QtWidgets.QWidget()
        mid_v = QtWidgets.QVBoxLayout(recipe_page)
        mid_v.addWidget(QtWidgets.QLabel("Recipe Details"))
        self.detail = QtWidgets.QTextEdit()
        self.detail.setReadOnly(True)
        mid_v.addWidget(self.detail)
        cook_h = QtWidgets.QHBoxLayout()
        self.cook_btn = QtWidgets.QPushButton("Start Cooking (Step-by-step)")
        self.cook_btn.clicked.connect(self.start_cooking)
        cook_h.addWidget(self.cook_btn)
        mid_v.addLayout(cook_h)
        self.mid_stack.addWidget(recipe_page)
        
        # Page 2: Meal Planner
        self.meal_planner_widget = MealPlannerWidget(self.db, self.gpt, parent=self)
        self.mid_stack.addWidget(self.meal_planner_widget)
        
        hbox.addWidget(self.mid_stack, 4)

        # Right: Chatbot
        right_v = QtWidgets.QVBoxLayout()
        right_v.addWidget(QtWidgets.QLabel("AI Cooking Assistant (Chatbot)"))
        self.chat_log = QtWidgets.QTextEdit()
        self.chat_log.setReadOnly(True)
        right_v.addWidget(self.chat_log)
        chat_h = QtWidgets.QHBoxLayout()
        self.chat_input = QtWidgets.QLineEdit()
        self.chat_input.setPlaceholderText("Ask the assistant (e.g., 'How to chop onions?')...")
        self.chat_send = QtWidgets.QPushButton("Send")
        self.chat_send.clicked.connect(self.send_chat)
        chat_h.addWidget(self.chat_input)
        chat_h.addWidget(self.chat_send)
        right_v.addLayout(chat_h)
        hbox.addLayout(right_v, 3)

        # Load recipes
        self.load_recipes()

    def load_recipes(self):
        self.recipe_list.clear()
        self.recipes = self.db.get_all_recipes()
        for r in self.recipes:
            item = QtWidgets.QListWidgetItem(r["title"])
            item.setData(QtCore.Qt.UserRole, r["id"])
            self.recipe_list.addItem(item)

    def on_recipe_selected(self, item):
        rid = item.data(QtCore.Qt.UserRole)
        r = self.db.get_recipe_by_id(rid)
        if not r:
            return
        self.current_recipe = r
        self.show_recipe(r)
        self.mid_stack.setCurrentIndex(0)
        missing = self.db.get_missing_ingredients_for_recipe(rid)
        if missing:
            add = QtWidgets.QMessageBox.question(self, "Add to grocery?",
                                                 f"The following items are missing from your pantry:\n{', '.join(missing)}\n\nAdd them to grocery list?",
                                                 QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No)
            if add == QtWidgets.QMessageBox.Yes:
                for it in missing:
                    self.db.add_grocery_item(it)
                QtWidgets.QMessageBox.information(self, "Grocery", "Missing items added to grocery list.")

    def show_recipe(self, r):
        txt = []
        txt.append(f"Title: {r['title']}")
        txt.append(f"Time: {r.get('time','?')} minutes | Difficulty: {r.get('difficulty','?')}")
        txt.append("\nIngredients:")
        for ing in r['ingredients']:
            txt.append(f" - {ing}")
        txt.append("\nSteps:")
        for i, s in enumerate(r['steps'], 1):
            txt.append(f" {i}. {s}")
        self.detail.setPlainText('\n'.join(txt))

    def find_recipes(self):
        raw = self.ing_input.text().strip()
        if not raw:
            QtWidgets.QMessageBox.information(self, "Input needed", "Please enter ingredients separated by commas.")
            return
        ingredients = [i.strip().lower() for i in raw.split(",") if i.strip()]
        matches = self.db.search_by_ingredients(ingredients)
        if matches:
            self.recipe_list.clear()
            for r in matches:
                item = QtWidgets.QListWidgetItem(f"{r['title']}  (match: {r['match_percent']}%)")
                item.setData(QtCore.Qt.UserRole, r['id'])
                self.recipe_list.addItem(item)
        else:
            # Ask GPT for ideas
            suggestion = self.gpt.suggest_recipes_with_gpt(ingredients, [])
            QtWidgets.QMessageBox.information(self, "No local matches — GPT suggestions", suggestion)

    def manage_pantry(self):
        dlg = PantryDialog(self.db, parent=self)
        dlg.exec_()

    def show_grocery(self):
        dlg = GroceryDialog(self.db, parent=self)
        dlg.exec_()

    def show_meal_planner(self):
        self.mid_stack.setCurrentIndex(1)
        self.meal_planner_widget.load_plan()

    def send_chat(self):
        msg = self.chat_input.text().strip()
        if not msg:
            return
        self.chat_log.append(f"You: {msg}\n")
        # include context if a recipe is selected
        context = None
        if hasattr(self, 'current_recipe'):
            context = self.current_recipe
        resp = self.gpt.chat_with_gpt(msg, context=context)
        self.chat_log.append(f"Assistant: {resp}\n")
        self.chat_input.clear()

    def start_cooking(self):
        if not hasattr(self, 'current_recipe'):
            QtWidgets.QMessageBox.information(self, "No recipe selected", "Please select a recipe first.")
            return
        dlg = StepByStepDialog(self.db, self.gpt, self.current_recipe, parent=self)
        dlg.exec_()

# Simple dialogs for pantry and grocery
class PantryDialog(QtWidgets.QDialog):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Pantry")
        self.db = db
        v = QtWidgets.QVBoxLayout(self)
        self.listw = QtWidgets.QListWidget()
        v.addWidget(self.listw)
        h = QtWidgets.QHBoxLayout()
        self.add_line = QtWidgets.QLineEdit()
        self.add_btn = QtWidgets.QPushButton("Add")
        self.add_btn.clicked.connect(self.add_item)
        self.remove_btn = QtWidgets.QPushButton("Remove Selected")
        self.remove_btn.clicked.connect(self.remove_item)
        h.addWidget(self.add_line)
        h.addWidget(self.add_btn)
        h.addWidget(self.remove_btn)
        v.addLayout(h)
        self.load_items()

    def load_items(self):
        self.listw.clear()
        for it in self.db.get_pantry_items():
            self.listw.addItem(it)

    def add_item(self):
        it = self.add_line.text().strip()
        if not it:
            return
        self.db.add_pantry_item(it)
        self.add_line.clear()
        self.load_items()

    def remove_item(self):
        sel = self.listw.currentItem()
        if not sel:
            return
        name = sel.text()
        self.db.remove_pantry_item(name)
        self.load_items()

class GroceryDialog(QtWidgets.QDialog):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Grocery List")
        self.db = db
        v = QtWidgets.QVBoxLayout(self)
        self.listw = QtWidgets.QListWidget()
        v.addWidget(self.listw)
        h = QtWidgets.QHBoxLayout()
        self.add_line = QtWidgets.QLineEdit()
        self.add_btn = QtWidgets.QPushButton("Add")
        self.add_btn.clicked.connect(self.add_item)
        self.remove_btn = QtWidgets.QPushButton("Remove Selected")
        self.remove_btn.clicked.connect(self.remove_item)
        self.export_btn = QtWidgets.QPushButton("Export as text file")
        self.export_btn.clicked.connect(self.export_file)
        h.addWidget(self.add_line)
        h.addWidget(self.add_btn)
        h.addWidget(self.remove_btn)
        h.addWidget(self.export_btn)
        v.addLayout(h)
        self.load_items()

    def load_items(self):
        self.listw.clear()
        for it in self.db.get_grocery_items():
            self.listw.addItem(it)

    def add_item(self):
        it = self.add_line.text().strip()
        if not it:
            return
        self.db.add_grocery_item(it)
        self.add_line.clear()
        self.load_items()

    def remove_item(self):
        sel = self.listw.currentItem()
        if not sel:
            return
        name = sel.text()
        self.db.remove_grocery_item(name)
        self.load_items()

    def export_file(self):
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Save grocery list", "grocery_list.txt", "Text files (*.txt)")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as f:
            for it in self.db.get_grocery_items():
                f.write(it + "\n")
        QtWidgets.QMessageBox.information(self, "Saved", f"Grocery list saved to {path}")

class StepByStepDialog(QtWidgets.QDialog):
    def __init__(self, db, gpt, recipe, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Cooking: {recipe['title']}")
        self.recipe = recipe
        self.db = db
        self.gpt = gpt
        self.index = 0
        v = QtWidgets.QVBoxLayout(self)
        self.step_label = QtWidgets.QLabel()
        self.step_label.setWordWrap(True)
        v.addWidget(self.step_label)
        h = QtWidgets.QHBoxLayout()
        self.prev_btn = QtWidgets.QPushButton("Previous")
        self.prev_btn.clicked.connect(self.prev_step)
        self.next_btn = QtWidgets.QPushButton("Next")
        self.next_btn.clicked.connect(self.next_step)
        self.tip_btn = QtWidgets.QPushButton("Ask Tip")
        self.tip_btn.clicked.connect(self.ask_tip)
        h.addWidget(self.prev_btn)
        h.addWidget(self.next_btn)
        h.addWidget(self.tip_btn)
        v.addLayout(h)
        self.update_step()

    def update_step(self):
        s = self.recipe['steps'][self.index]
        self.step_label.setText(f"Step {self.index+1} of {len(self.recipe['steps'])}:\n\n{s}")

    def next_step(self):
        if self.index < len(self.recipe['steps']) - 1:
            self.index += 1
            self.update_step()

    def prev_step(self):
        if self.index > 0:
            self.index -= 1
            self.update_step()

    def ask_tip(self):
        step_text = self.recipe['steps'][self.index]
        prompt = f"I am on this recipe step: '{step_text}'. Give me a short, practical tip related to this step."
        resp = self.gpt.chat_with_gpt(prompt, context=self.recipe)
        QtWidgets.QMessageBox.information(self, "Tip", resp)


class MealPlannerWidget(QtWidgets.QWidget):
    DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    MEAL_TYPES = ["Breakfast", "Lunch", "Dinner"]
    
    def __init__(self, db, gpt, parent=None):
        super().__init__(parent)
        self.db = db
        self.gpt = gpt
        self.week_start = self.get_current_week_start()
        self.meal_cells = {}
        self.setup_ui()
        
    def get_current_week_start(self):
        today = datetime.now()
        monday = today - timedelta(days=today.weekday())
        return monday.strftime("%Y-%m-%d")
    
    def setup_ui(self):
        main_layout = QtWidgets.QVBoxLayout(self)
        
        header_layout = QtWidgets.QHBoxLayout()
        header_layout.addWidget(QtWidgets.QLabel("<b>Weekly Meal Planner</b>"))
        
        self.week_label = QtWidgets.QLabel()
        self.update_week_label()
        header_layout.addWidget(self.week_label)
        
        prev_week_btn = QtWidgets.QPushButton("< Prev Week")
        prev_week_btn.clicked.connect(self.prev_week)
        next_week_btn = QtWidgets.QPushButton("Next Week >")
        next_week_btn.clicked.connect(self.next_week)
        header_layout.addWidget(prev_week_btn)
        header_layout.addWidget(next_week_btn)
        
        generate_btn = QtWidgets.QPushButton("Generate Smart Plan")
        generate_btn.clicked.connect(self.generate_smart_plan)
        header_layout.addWidget(generate_btn)
        
        shopping_btn = QtWidgets.QPushButton("Generate Shopping List")
        shopping_btn.clicked.connect(self.generate_shopping_list)
        header_layout.addWidget(shopping_btn)
        
        nutrition_btn = QtWidgets.QPushButton("Check Nutrition Balance")
        nutrition_btn.clicked.connect(self.check_nutrition)
        header_layout.addWidget(nutrition_btn)
        
        header_layout.addStretch()
        main_layout.addLayout(header_layout)
        
        grid_widget = QtWidgets.QWidget()
        self.grid_layout = QtWidgets.QGridLayout(grid_widget)
        self.grid_layout.setSpacing(2)
        
        self.grid_layout.addWidget(QtWidgets.QLabel("<b>Meal</b>"), 0, 0)
        for col, day in enumerate(self.DAYS, 1):
            label = QtWidgets.QLabel(f"<b>{day}</b>")
            label.setAlignment(Qt.AlignCenter)
            self.grid_layout.addWidget(label, 0, col)
        
        for row, meal_type in enumerate(self.MEAL_TYPES, 1):
            label = QtWidgets.QLabel(f"<b>{meal_type}</b>")
            label.setAlignment(Qt.AlignCenter)
            self.grid_layout.addWidget(label, row, 0)
            
            for col, day_idx in enumerate(range(7), 1):
                cell = MealCellWidget(day_idx, meal_type, self.db, self)
                cell.meal_changed.connect(self.on_meal_changed)
                cell.recipe_clicked.connect(self.on_recipe_clicked)
                self.meal_cells[(day_idx, meal_type)] = cell
                self.grid_layout.addWidget(cell, row, col)
        
        scroll = QtWidgets.QScrollArea()
        scroll.setWidget(grid_widget)
        scroll.setWidgetResizable(True)
        main_layout.addWidget(scroll)
        
    def update_week_label(self):
        week_start_date = datetime.strptime(self.week_start, "%Y-%m-%d")
        week_end_date = week_start_date + timedelta(days=6)
        self.week_label.setText(f"Week: {week_start_date.strftime('%Y-%m-%d')} to {week_end_date.strftime('%Y-%m-%d')}")
        
    def prev_week(self):
        current = datetime.strptime(self.week_start, "%Y-%m-%d")
        new_start = current - timedelta(days=7)
        self.week_start = new_start.strftime("%Y-%m-%d")
        self.update_week_label()
        self.load_plan()
        
    def next_week(self):
        current = datetime.strptime(self.week_start, "%Y-%m-%d")
        new_start = current + timedelta(days=7)
        self.week_start = new_start.strftime("%Y-%m-%d")
        self.update_week_label()
        self.load_plan()
        
    def load_plan(self):
        plan = self.db.get_meal_plan(self.week_start)
        for (day_idx, meal_type), cell in self.meal_cells.items():
            if day_idx in plan and meal_type in plan[day_idx]:
                meal = plan[day_idx][meal_type]
                cell.set_meal(meal)
            else:
                cell.clear_meal()
                
    def on_meal_changed(self, day_idx, meal_type):
        cell = self.meal_cells.get((day_idx, meal_type))
        if cell:
            meal_data = cell.get_meal_data()
            if meal_data["type"] == "recipe":
                self.db.save_meal_plan(self.week_start, day_idx, meal_type, recipe_id=meal_data["recipe_id"])
            elif meal_data["type"] == "custom":
                self.db.save_meal_plan(self.week_start, day_idx, meal_type, custom_meal=meal_data["custom_meal"])
            else:
                self.db.save_meal_plan(self.week_start, day_idx, meal_type)
                
    def on_recipe_clicked(self, recipe_id):
        recipe = self.db.get_recipe_by_id(recipe_id)
        if recipe:
            dlg = RecipeDetailDialog(recipe, self)
            dlg.exec_()
            
    def generate_smart_plan(self):
        dlg = PlanPreferencesDialog(self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            preferences = dlg.get_preferences()
            self.do_generate_plan(preferences)
            
    def do_generate_plan(self, preferences):
        all_recipes = self.db.get_all_recipes()
        
        if not all_recipes:
            QtWidgets.QMessageBox.warning(self, "No Recipes", "No recipes available in database. Please add some recipes first.")
            return
        
        if self.gpt.available:
            self.generate_plan_with_gpt(all_recipes, preferences)
        else:
            self.generate_plan_locally(all_recipes, preferences)
            
    def generate_plan_with_gpt(self, all_recipes, preferences):
        recipes_info = [{"id": r["id"], "title": r["title"], "ingredients": r["ingredients"], 
                         "time": r.get("time", 0), "difficulty": r.get("difficulty", "Easy")} 
                        for r in all_recipes]
        
        prompt = f"""You are a meal planning assistant. Generate a 7-day meal plan with breakfast, lunch, and dinner for each day.

Available recipes in database:
{json.dumps(recipes_info, indent=2)}

User preferences:
- Diet type: {preferences.get('diet_type', 'Any')}
- Cuisine preference: {preferences.get('cuisine', 'Any')}
- Time constraint: {preferences.get('time_constraint', 'None')} minutes max per meal
- Restrictions: {preferences.get('restrictions', 'None')}

Return a JSON object with this exact structure:
{{
    "plan": [
        {{"day": 0, "breakfast": recipe_id_or_title, "lunch": recipe_id_or_title, "dinner": recipe_id_or_title}},
        ...
    ]
}}

Day 0 = Monday, Day 6 = Sunday. Use recipe IDs if available, or suggest custom meal names if no suitable recipe exists.
Only return the JSON, no other text."""

        response = self.gpt.chat_with_gpt(prompt)
        
        try:
            json_start = response.find('{')
            json_end = response.rfind('}') + 1
            if json_start >= 0 and json_end > json_start:
                json_str = response[json_start:json_end]
                plan_data = json.loads(json_str)
                
                self.db.clear_meal_plan(self.week_start)
                
                for day_plan in plan_data.get("plan", []):
                    day_idx = day_plan.get("day", 0)
                    for meal_type in ["breakfast", "lunch", "dinner"]:
                        meal_value = day_plan.get(meal_type)
                        if meal_value:
                            if isinstance(meal_value, int):
                                self.db.save_meal_plan(self.week_start, day_idx, meal_type.capitalize(), recipe_id=meal_value)
                            else:
                                matching = [r for r in all_recipes if r["title"].lower() == meal_value.lower()]
                                if matching:
                                    self.db.save_meal_plan(self.week_start, day_idx, meal_type.capitalize(), recipe_id=matching[0]["id"])
                                else:
                                    self.db.save_meal_plan(self.week_start, day_idx, meal_type.capitalize(), custom_meal=meal_value)
                                    
                self.load_plan()
                QtWidgets.QMessageBox.information(self, "Success", "Meal plan generated successfully!")
            else:
                QtWidgets.QMessageBox.warning(self, "Error", "Could not parse AI response. Please try again.")
        except json.JSONDecodeError as e:
            QtWidgets.QMessageBox.warning(self, "Error", f"Failed to parse plan: {e}\n\nResponse: {response}")
            
    def generate_plan_locally(self, all_recipes, preferences):
        import random
        
        filtered_recipes = all_recipes[:]
        
        time_limit = preferences.get('time_constraint')
        if time_limit and time_limit > 0:
            filtered_recipes = [r for r in filtered_recipes if r.get('time', 999) <= time_limit]
        
        if not filtered_recipes:
            filtered_recipes = all_recipes
        
        self.db.clear_meal_plan(self.week_start)
        
        meal_types = ["Breakfast", "Lunch", "Dinner"]
        used_recipes = set()
        
        for day_idx in range(7):
            for meal_type in meal_types:
                available = [r for r in filtered_recipes if r["id"] not in used_recipes]
                if not available:
                    available = filtered_recipes
                    used_recipes = set()
                
                if available:
                    recipe = random.choice(available)
                    used_recipes.add(recipe["id"])
                    self.db.save_meal_plan(self.week_start, day_idx, meal_type, recipe_id=recipe["id"])
        
        self.load_plan()
        QtWidgets.QMessageBox.information(self, "Success", "Meal plan generated successfully!\n\n(Note: Using local generation. Set OPENAI_API_KEY for AI-powered planning.)")
            
    def generate_shopping_list(self):
        ingredients = self.db.get_all_ingredients_for_week(self.week_start)
        pantry_items = [p.lower() for p in self.db.get_pantry_items()]
        
        shopping_list = []
        for ing in ingredients:
            ing_lower = ing.lower()
            if not any(ing_lower in p for p in pantry_items):
                shopping_list.append(ing)
        
        dlg = ShoppingListDialog(shopping_list, self.db, self)
        dlg.exec_()
        
    def check_nutrition(self):
        plan = self.db.get_meal_plan(self.week_start)
        meals_info = []
        
        for day in sorted(plan.keys()):
            for meal_type in self.MEAL_TYPES:
                if meal_type in plan[day]:
                    meal = plan[day][meal_type]
                    if meal["type"] == "recipe" and meal["data"]:
                        meals_info.append({
                            "day": self.DAYS[day],
                            "meal": meal_type,
                            "title": meal["data"]["title"],
                            "ingredients": meal["data"]["ingredients"]
                        })
                    elif meal["type"] == "custom":
                        meals_info.append({
                            "day": self.DAYS[day],
                            "meal": meal_type,
                            "title": meal["data"],
                            "ingredients": []
                        })
        
        if not meals_info:
            QtWidgets.QMessageBox.information(self, "No Data", "No meals planned for this week.")
            return
            
        prompt = f"""Analyze the nutritional balance of this weekly meal plan:

{json.dumps(meals_info, indent=2)}

Provide a brief analysis covering:
1. Overall nutritional balance (protein, carbs, vegetables, etc.)
2. Variety assessment
3. Suggestions for improvement

Keep the response concise (under 300 words)."""

        response = self.gpt.chat_with_gpt(prompt)
        
        dlg = NutritionResultDialog(response, self)
        dlg.exec_()


class MealCellWidget(QtWidgets.QFrame):
    meal_changed = QtCore.pyqtSignal(int, str)
    recipe_clicked = QtCore.pyqtSignal(int)
    
    def __init__(self, day_idx, meal_type, db, parent=None):
        super().__init__(parent)
        self.day_idx = day_idx
        self.meal_type = meal_type
        self.db = db
        self.recipe_id = None
        self.custom_meal = None
        self.setup_ui()
        
    def setup_ui(self):
        self.setFrameStyle(QtWidgets.QFrame.Box | QtWidgets.QFrame.Raised)
        self.setLineWidth(1)
        self.setMinimumHeight(80)
        self.setAcceptDrops(True)
        
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        
        self.title_label = QtWidgets.QLabel("Empty")
        self.title_label.setWordWrap(True)
        self.title_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.title_label)
        
        btn_layout = QtWidgets.QHBoxLayout()
        
        self.select_btn = QtWidgets.QPushButton("Select")
        self.select_btn.clicked.connect(self.select_recipe)
        btn_layout.addWidget(self.select_btn)
        
        self.custom_btn = QtWidgets.QPushButton("Custom")
        self.custom_btn.clicked.connect(self.add_custom)
        btn_layout.addWidget(self.custom_btn)
        
        self.clear_btn = QtWidgets.QPushButton("X")
        self.clear_btn.setFixedWidth(24)
        self.clear_btn.clicked.connect(self.clear_meal)
        btn_layout.addWidget(self.clear_btn)
        
        layout.addLayout(btn_layout)
        
    def set_meal(self, meal):
        if meal["type"] == "recipe" and meal["data"]:
            self.recipe_id = meal["data"]["id"]
            self.custom_meal = None
            self.title_label.setText(meal["data"]["title"])
            self.title_label.setStyleSheet("color: #2196F3; font-weight: bold;")
        elif meal["type"] == "custom":
            self.recipe_id = None
            self.custom_meal = meal["data"]
            self.title_label.setText(meal["data"])
            self.title_label.setStyleSheet("color: #4CAF50; font-style: italic;")
            
    def clear_meal(self):
        self.recipe_id = None
        self.custom_meal = None
        self.title_label.setText("Empty")
        self.title_label.setStyleSheet("")
        self.meal_changed.emit(self.day_idx, self.meal_type)
        
    def get_meal_data(self):
        if self.recipe_id:
            return {"type": "recipe", "recipe_id": self.recipe_id}
        elif self.custom_meal:
            return {"type": "custom", "custom_meal": self.custom_meal}
        return {"type": "empty"}
        
    def select_recipe(self):
        dlg = RecipeSelectDialog(self.db, self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            recipe = dlg.get_selected_recipe()
            if recipe:
                self.recipe_id = recipe["id"]
                self.custom_meal = None
                self.title_label.setText(recipe["title"])
                self.title_label.setStyleSheet("color: #2196F3; font-weight: bold;")
                self.meal_changed.emit(self.day_idx, self.meal_type)
                
    def add_custom(self):
        text, ok = QtWidgets.QInputDialog.getText(self, "Custom Meal", "Enter meal name:")
        if ok and text.strip():
            self.recipe_id = None
            self.custom_meal = text.strip()
            self.title_label.setText(text.strip())
            self.title_label.setStyleSheet("color: #4CAF50; font-style: italic;")
            self.meal_changed.emit(self.day_idx, self.meal_type)
            
    def mouseDoubleClickEvent(self, event):
        if self.recipe_id:
            self.recipe_clicked.emit(self.recipe_id)


class RecipeSelectDialog(QtWidgets.QDialog):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Select Recipe")
        self.resize(400, 500)
        self.db = db
        self.selected_recipe = None
        self.setup_ui()
        
    def setup_ui(self):
        layout = QtWidgets.QVBoxLayout(self)
        
        search_layout = QtWidgets.QHBoxLayout()
        self.search_input = QtWidgets.QLineEdit()
        self.search_input.setPlaceholderText("Search recipes...")
        self.search_input.textChanged.connect(self.filter_recipes)
        search_layout.addWidget(self.search_input)
        layout.addLayout(search_layout)
        
        self.recipe_list = QtWidgets.QListWidget()
        self.recipe_list.itemDoubleClicked.connect(self.on_double_click)
        layout.addWidget(self.recipe_list)
        
        btn_layout = QtWidgets.QHBoxLayout()
        select_btn = QtWidgets.QPushButton("Select")
        select_btn.clicked.connect(self.select_and_close)
        cancel_btn = QtWidgets.QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(select_btn)
        btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout)
        
        self.load_recipes()
        
    def load_recipes(self, filter_text=""):
        self.recipe_list.clear()
        recipes = self.db.get_all_recipes()
        for r in recipes:
            if filter_text.lower() in r["title"].lower():
                item = QtWidgets.QListWidgetItem(r["title"])
                item.setData(QtCore.Qt.UserRole, r["id"])
                self.recipe_list.addItem(item)
                
    def filter_recipes(self, text):
        self.load_recipes(text)
        
    def on_double_click(self, item):
        self.select_and_close()
        
    def select_and_close(self):
        item = self.recipe_list.currentItem()
        if item:
            rid = item.data(QtCore.Qt.UserRole)
            self.selected_recipe = self.db.get_recipe_by_id(rid)
            self.accept()
            
    def get_selected_recipe(self):
        return self.selected_recipe


class RecipeDetailDialog(QtWidgets.QDialog):
    def __init__(self, recipe, parent=None):
        super().__init__(parent)
        self.setWindowTitle(recipe["title"])
        self.resize(400, 400)
        self.recipe = recipe
        self.setup_ui()
        
    def setup_ui(self):
        layout = QtWidgets.QVBoxLayout(self)
        
        info_label = QtWidgets.QLabel(f"<b>Time:</b> {self.recipe.get('time', '?')} min | <b>Difficulty:</b> {self.recipe.get('difficulty', '?')}")
        layout.addWidget(info_label)
        
        layout.addWidget(QtWidgets.QLabel("<b>Ingredients:</b>"))
        ing_list = QtWidgets.QListWidget()
        for ing in self.recipe["ingredients"]:
            ing_list.addItem(ing)
        layout.addWidget(ing_list)
        
        layout.addWidget(QtWidgets.QLabel("<b>Steps:</b>"))
        steps_text = QtWidgets.QTextEdit()
        steps_text.setReadOnly(True)
        steps_text.setPlainText("\n".join(f"{i+1}. {s}" for i, s in enumerate(self.recipe["steps"])))
        layout.addWidget(steps_text)
        
        close_btn = QtWidgets.QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn)


class PlanPreferencesDialog(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Plan Preferences")
        self.setup_ui()
        
    def setup_ui(self):
        layout = QtWidgets.QVBoxLayout(self)
        
        form_layout = QtWidgets.QFormLayout()
        
        self.diet_combo = QtWidgets.QComboBox()
        self.diet_combo.addItems(["Any", "Vegetarian", "Vegan", "Keto", "Low-carb", "Mediterranean"])
        form_layout.addRow("Diet Type:", self.diet_combo)
        
        self.cuisine_combo = QtWidgets.QComboBox()
        self.cuisine_combo.addItems(["Any", "Chinese", "Italian", "Mexican", "Japanese", "Indian", "American"])
        form_layout.addRow("Cuisine:", self.cuisine_combo)
        
        self.time_spin = QtWidgets.QSpinBox()
        self.time_spin.setRange(0, 180)
        self.time_spin.setValue(0)
        self.time_spin.setSuffix(" minutes")
        form_layout.addRow("Max Time per Meal:", self.time_spin)
        
        self.restrictions_input = QtWidgets.QLineEdit()
        self.restrictions_input.setPlaceholderText("e.g., no nuts, no dairy")
        form_layout.addRow("Restrictions:", self.restrictions_input)
        
        layout.addLayout(form_layout)
        
        btn_layout = QtWidgets.QHBoxLayout()
        generate_btn = QtWidgets.QPushButton("Generate Plan")
        generate_btn.clicked.connect(self.accept)
        cancel_btn = QtWidgets.QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(generate_btn)
        btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout)
        
    def get_preferences(self):
        time_val = self.time_spin.value()
        return {
            "diet_type": self.diet_combo.currentText(),
            "cuisine": self.cuisine_combo.currentText(),
            "time_constraint": time_val if time_val > 0 else None,
            "restrictions": self.restrictions_input.text() or None
        }


class ShoppingListDialog(QtWidgets.QDialog):
    def __init__(self, items, db, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Shopping List")
        self.resize(400, 500)
        self.items = items
        self.db = db
        self.setup_ui()
        
    def setup_ui(self):
        layout = QtWidgets.QVBoxLayout(self)
        
        layout.addWidget(QtWidgets.QLabel("<b>Items to buy (not in pantry):</b>"))
        
        self.list_widget = QtWidgets.QListWidget()
        for item in self.items:
            list_item = QtWidgets.QListWidgetItem(item)
            list_item.setCheckState(Qt.Unchecked)
            self.list_widget.addItem(list_item)
        layout.addWidget(self.list_widget)
        
        btn_layout = QtWidgets.QHBoxLayout()
        
        add_to_pantry_btn = QtWidgets.QPushButton("Add Checked to Pantry")
        add_to_pantry_btn.clicked.connect(self.add_to_pantry)
        btn_layout.addWidget(add_to_pantry_btn)
        
        export_btn = QtWidgets.QPushButton("Export")
        export_btn.clicked.connect(self.export_list)
        btn_layout.addWidget(export_btn)
        
        close_btn = QtWidgets.QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        btn_layout.addWidget(close_btn)
        
        layout.addLayout(btn_layout)
        
    def add_to_pantry(self):
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            if item.checkState() == Qt.Checked:
                self.db.add_pantry_item(item.text())
        QtWidgets.QMessageBox.information(self, "Done", "Checked items added to pantry.")
        
    def export_list(self):
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Save Shopping List", "shopping_list.txt", "Text files (*.txt)")
        if path:
            with open(path, "w", encoding="utf-8") as f:
                for item in self.items:
                    f.write(item + "\n")
            QtWidgets.QMessageBox.information(self, "Saved", f"Shopping list saved to {path}")


class NutritionResultDialog(QtWidgets.QDialog):
    def __init__(self, analysis, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Nutrition Analysis")
        self.resize(500, 400)
        self.analysis = analysis
        self.setup_ui()
        
    def setup_ui(self):
        layout = QtWidgets.QVBoxLayout(self)
        
        text_edit = QtWidgets.QTextEdit()
        text_edit.setReadOnly(True)
        text_edit.setPlainText(self.analysis)
        layout.addWidget(text_edit)
        
        close_btn = QtWidgets.QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn)

def main():
    app = QtWidgets.QApplication(sys.argv)
    w = MainWindow()
    w.show()
    sys.exit(app.exec_())

if __name__ == '__main__':
    main()
