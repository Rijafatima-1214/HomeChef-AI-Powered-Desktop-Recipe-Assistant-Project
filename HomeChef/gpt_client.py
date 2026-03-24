#!/usr/bin/env python3
"""
gpt_client.py
Simple wrapper to call OpenAI GPT. If no API key is found it returns a helpful fallback.
"""
import os, json
from typing import List

OPENAI_KEY = os.getenv("OPENAI_API_KEY")

client = None
try:
    from openai import OpenAI
    if OPENAI_KEY:
        client = OpenAI(api_key=OPENAI_KEY)
except Exception:
    OpenAI = None
    client = None

def _safe_response(prompt: str) -> str:
    # A lightweight fallback if OpenAI key is missing or package not available.
    # Keep it short and useful.
    if "recipe" in prompt.lower() or "with" in prompt.lower():
        return "Try simple dishes like pancakes, omelette, or a tomato pasta. Combine flour, egg and milk for pancakes; eggs and milk for scrambled eggs; pasta with tomatoes and garlic for a quick pasta."
    return "I don't have access to the OpenAI API right now. Please set OPENAI_API_KEY environment variable to enable full AI features."

class GPTClient:
    def __init__(self):
        self.available = (OPENAI_KEY is not None) and (client is not None)

    def suggest_recipes_with_gpt(self, ingredients: List[str], db_matches: List[dict]) -> str:
        prompt = f"""You are a helpful cooking assistant. The user has the following ingredients: {', '.join(ingredients)}.
First, if any good simple recipes come to mind, list 3 short recipe ideas (title + 1-line description).
Second, if database matches exist, mention them briefly.
Third, give 3 substitution suggestions for common missing items."""
        if not self.available:
            return _safe_response(prompt)
        try:
            messages = [
                {"role":"system", "content":"You are a helpful cooking assistant that gives concise recipe ideas and substitutions."},
                {"role":"user", "content": prompt}
            ]
            resp = client.chat.completions.create(model="gpt-3.5-turbo", messages=messages, max_tokens=300)
            return resp.choices[0].message.content.strip()
        except Exception as e:
            return f"(OpenAI error) {e}"

    def chat_with_gpt(self, message: str, context: dict=None) -> str:
        prompt = message
        if context:
            prompt = f"Context: Recipe {context.get('title')} with ingredients {', '.join(context.get('ingredients', []))}.\nUser: {message}"
        if not self.available:
            return _safe_response(prompt)
        try:
            messages = [
                {"role":"system", "content":"You are a helpful, concise cooking assistant."},
                {"role":"user", "content": prompt}
            ]
            resp = client.chat.completions.create(model="gpt-3.5-turbo", messages=messages, max_tokens=300)
            return resp.choices[0].message.content.strip()
        except Exception as e:
            return f"(OpenAI error) {e}"

    def generate_meal_plan(self, preferences: dict, available_recipes: list) -> str:
        """Generate a 7-day meal plan based on user preferences"""
        recipe_titles = [r['title'] for r in available_recipes]

        prompt = f"""Generate a 7-day meal plan (breakfast, lunch, dinner) with these preferences:
        - Diet type: {preferences.get('diet_type', 'Any')}
        - Maximum cooking time per meal: {preferences.get('max_time', 30)} minutes
        - Difficulty preference: {preferences.get('difficulty', 'Any')}
        - Excluded ingredients: {', '.join(preferences.get('excluded', [])) if preferences.get('excluded') else 'None'}

        Available recipes in the database: {', '.join(recipe_titles)}

        Please provide the meal plan in JSON format with this structure:
        {{
            "days": [
                {{
                    "day": 1,
                    "meals": {{
                        "Breakfast": "Recipe Name",
                        "Lunch": "Recipe Name",
                        "Dinner": "Recipe Name"
                    }}
                }}
            ]
        }}

        Only use recipe names from the available list. For variety, try not to repeat dishes.
        Respond ONLY with the JSON, no extra text."""

        if not self.available:
            return self._fallback_meal_plan(available_recipes)

        try:
            messages = [
                {"role": "system", "content": "You are a meal planning expert that responds only in valid JSON format."},
                {"role": "user", "content": prompt}
            ]
            resp = client.chat.completions.create(model="gpt-3.5-turbo", messages=messages, max_tokens=500)
            return resp.choices[0].message.content.strip()
        except Exception as e:
            print(f"GPT Error: {e}")
            return self._fallback_meal_plan(available_recipes)

    def _fallback_meal_plan(self, available_recipes):
        """Generate a simple fallback meal plan when GPT is not available"""
        import random
        meal_plan = {"days": []}
        meal_types = ["Breakfast", "Lunch", "Dinner"]

        for day in range(1, 8):
            day_meals = {}
            for meal_type in meal_types:
                if available_recipes:
                    day_meals[meal_type] = random.choice(available_recipes)['title']
                else:
                    day_meals[meal_type] = f"{meal_type} Option"
            meal_plan["days"].append({"day": day, "meals": day_meals})

        return json.dumps(meal_plan)
