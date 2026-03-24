#!/usr/bin/env python3
import os, sqlite3, json
from typing import List

class Database:
    def __init__(self, path="homechef.db"):
        self.path = path

    def get_conn(self):
        return sqlite3.connect(self.path)

    def init_db(self):
        first = not os.path.exists(self.path)
        conn = self.get_conn()
        cur = conn.cursor()
        # recipes: ingredients and steps stored as JSON text
        cur.execute("""
        CREATE TABLE IF NOT EXISTS recipes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT UNIQUE,
            ingredients TEXT,
            steps TEXT,
            time INTEGER,
            difficulty TEXT
        )
        """)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS pantry (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE
        )
        """)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS grocery (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE
        )
        """)
        conn.commit()
        # seed data if new
        if first:
            seed_path = os.path.join(os.path.dirname(__file__), "seed_recipes.json")
            if os.path.exists(seed_path):
                with open(seed_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                for r in data:
                    self.add_recipe(r['title'], r['ingredients'], r['steps'], r.get('time',0), r.get('difficulty','Easy'))
        conn.close()

    def add_recipe(self, title, ingredients: List[str], steps: List[str], time=0, difficulty="Easy"):
        conn = self.get_conn()
        cur = conn.cursor()
        try:
            cur.execute("INSERT OR IGNORE INTO recipes (title, ingredients, steps, time, difficulty) VALUES (?, ?, ?, ?, ?)",
                        (title, json.dumps(ingredients), json.dumps(steps), time, difficulty))
            conn.commit()
        finally:
            conn.close()

    def get_all_recipes(self):
        conn = self.get_conn()
        cur = conn.cursor()
        cur.execute("SELECT id, title, ingredients, steps, time, difficulty FROM recipes ORDER BY title")
        rows = cur.fetchall()
        conn.close()
        out = []
        for r in rows:
            out.append({
                "id": r[0],
                "title": r[1],
                "ingredients": json.loads(r[2]),
                "steps": json.loads(r[3]),
                "time": r[4],
                "difficulty": r[5]
            })
        return out

    def get_recipe_by_id(self, rid):
        conn = self.get_conn()
        cur = conn.cursor()
        cur.execute("SELECT id, title, ingredients, steps, time, difficulty FROM recipes WHERE id=?", (rid,))
        r = cur.fetchone()
        conn.close()
        if not r:
            return None
        return {
            "id": r[0],
            "title": r[1],
            "ingredients": json.loads(r[2]),
            "steps": json.loads(r[3]),
            "time": r[4],
            "difficulty": r[5]
        }

    def search_by_ingredients(self, available_ingredients):
        # Simple match: percent of recipe ingredients that are present
        all_recipes = self.get_all_recipes()
        results = []
        for r in all_recipes:
            req = [i.lower() for i in r['ingredients']]
            have = set([i.lower() for i in available_ingredients])
            matched = [x for x in req if any(x in h for h in have)]
            percent = int(len(matched) / max(1, len(req)) * 100)
            if percent > 0:
                rr = r.copy()
                rr['match_percent'] = percent
                results.append(rr)
        # sort by highest match
        results.sort(key=lambda x: x['match_percent'], reverse=True)
        return results

    # Pantry functions
    def add_pantry_item(self, name):
        conn = self.get_conn()
        cur = conn.cursor()
        cur.execute("INSERT OR IGNORE INTO pantry (name) VALUES (?)", (name,))
        conn.commit()
        conn.close()

    def remove_pantry_item(self, name):
        conn = self.get_conn()
        cur = conn.cursor()
        cur.execute("DELETE FROM pantry WHERE name=?", (name,))
        conn.commit()
        conn.close()

    def get_pantry_items(self):
        conn = self.get_conn()
        cur = conn.cursor()
        cur.execute("SELECT name FROM pantry ORDER BY name")
        rows = [r[0] for r in cur.fetchall()]
        conn.close()
        return rows

    # Grocery functions
    def add_grocery_item(self, name):
        conn = self.get_conn()
        cur = conn.cursor()
        cur.execute("INSERT OR IGNORE INTO grocery (name) VALUES (?)", (name,))
        conn.commit()
        conn.close()

    def remove_grocery_item(self, name):
        conn = self.get_conn()
        cur = conn.cursor()
        cur.execute("DELETE FROM grocery WHERE name=?", (name,))
        conn.commit()
        conn.close()

    def get_grocery_items(self):
        conn = self.get_conn()
        cur = conn.cursor()
        cur.execute("SELECT name FROM grocery ORDER BY name")
        rows = [r[0] for r in cur.fetchall()]
        conn.close()
        return rows

    def get_missing_ingredients_for_recipe(self, recipe_id):
        r = self.get_recipe_by_id(recipe_id)
        if not r:
            return []
        pantry = [p.lower() for p in self.get_pantry_items()]
        missing = []
        for ing in r['ingredients']:
            # simple contains matching
            low = ing.lower()
            if not any(low in p for p in pantry):
                missing.append(ing)
        return missing

    # Meal Plan functions
    def create_meal_plan_table(self):
        """Create meal plan table if not exists, drop and recreate if structure is wrong"""
        conn = self.get_conn()
        cur = conn.cursor()
        
        # Check if table exists and has correct structure
        cur.execute("PRAGMA table_info(meal_plans)")
        columns = [col[1] for col in cur.fetchall()]
        
        # If table doesn't exist or has wrong columns, recreate it
        expected_columns = ['id', 'plan_name', 'plan_date', 'day', 'meal_type', 'recipe_id', 'custom_recipe']
        if not columns or columns != expected_columns:
            cur.execute("DROP TABLE IF EXISTS meal_plans")
            cur.execute("""
            CREATE TABLE meal_plans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                plan_name TEXT,
                plan_date DATE DEFAULT (date('now')),
                day INTEGER,
                meal_type TEXT,
                recipe_id INTEGER,
                custom_recipe TEXT,
                FOREIGN KEY (recipe_id) REFERENCES recipes (id)
            )
            """)
        
        conn.commit()
        conn.close()

    def save_meal_plan(self, plan_data, plan_name="默认计划"):
        """Save a meal plan
        plan_data: dict of (day, meal_type) -> recipe dict
        """
        conn = self.get_conn()
        cur = conn.cursor()
        try:
            # Clear existing plan for current week (simple approach)
            cur.execute("DELETE FROM meal_plans WHERE plan_name = ?", (plan_name,))
            
            for (day, meal_type), recipe in plan_data.items():
                if not recipe:
                    continue
                    
                recipe_id = recipe.get('id') if recipe.get('id') else None
                custom_recipe = None
                
                if not recipe_id:
                    # Save custom recipe as JSON
                    import json
                    custom_recipe = json.dumps(recipe)
                
                cur.execute("""
                INSERT INTO meal_plans (plan_name, day, meal_type, recipe_id, custom_recipe)
                VALUES (?, ?, ?, ?, ?)
                """, (plan_name, day, meal_type, recipe_id, custom_recipe))
            
            conn.commit()
        finally:
            conn.close()

    def load_meal_plan(self, plan_name="默认计划"):
        """Load a meal plan"""
        conn = self.get_conn()
        cur = conn.cursor()
        cur.execute("""
        SELECT day, meal_type, recipe_id, custom_recipe 
        FROM meal_plans 
        WHERE plan_name = ?
        """, (plan_name,))
        rows = cur.fetchall()
        conn.close()
        
        plan_data = {}
        import json
        
        for row in rows:
            day, meal_type, recipe_id, custom_recipe = row
            if recipe_id:
                recipe = self.get_recipe_by_id(recipe_id)
                plan_data[(day, meal_type)] = recipe
            elif custom_recipe:
                plan_data[(day, meal_type)] = json.loads(custom_recipe)
                
        return plan_data
