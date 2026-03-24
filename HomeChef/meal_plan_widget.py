#!/usr/bin/env python3
"""
Meal Plan Widget for HomeChef
Weekly meal planning with drag-and-drop support
"""

from PyQt5 import QtWidgets, QtCore, QtGui
import random
from typing import List, Dict

class MealItem(QtWidgets.QWidget):
    """单个餐食项，支持拖拽"""
    
    mealDropped = QtCore.pyqtSignal(str, int, str)  # day, meal_type, recipe_title
    mealReplaceRequested = QtCore.pyqtSignal(int, str)  # day, meal_type
    
    def __init__(self, day: int, meal_type: str, recipe_data: Dict = None, parent=None):
        super().__init__(parent)
        self.day = day
        self.meal_type = meal_type
        self.recipe_data = recipe_data
        
        self.setAcceptDrops(True)
        self.setup_ui()
        
    def setup_ui(self):
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(2)
        
        # 餐食类型标签
        type_label = QtWidgets.QLabel(self.meal_type)
        type_label.setAlignment(QtCore.Qt.AlignCenter)
        type_label.setStyleSheet("font-weight: bold; color: #666; font-size: 10px;")
        layout.addWidget(type_label)
        
        # 餐食内容区域
        self.content_widget = QtWidgets.QWidget()
        content_layout = QtWidgets.QVBoxLayout(self.content_widget)
        content_layout.setContentsMargins(4, 4, 4, 4)
        
        self.title_label = QtWidgets.QLabel("+ 添加食谱")
        self.title_label.setAlignment(QtCore.Qt.AlignCenter)
        self.title_label.setWordWrap(True)
        self.title_label.setStyleSheet("color: #888;")
        content_layout.addWidget(self.title_label)
        
        self.detail_label = QtWidgets.QLabel("")
        self.detail_label.setAlignment(QtCore.Qt.AlignCenter)
        self.detail_label.setStyleSheet("color: #999; font-size: 9px;")
        content_layout.addWidget(self.detail_label)
        
        layout.addWidget(self.content_widget)
        
        # 按钮区域
        btn_layout = QtWidgets.QHBoxLayout()
        self.replace_btn = QtWidgets.QPushButton("替换")
        self.replace_btn.setStyleSheet("font-size: 9px; padding: 2px 8px;")
        self.replace_btn.clicked.connect(self.request_replace)
        self.clear_btn = QtWidgets.QPushButton("清除")
        self.clear_btn.setStyleSheet("font-size: 9px; padding: 2px 8px;")
        self.clear_btn.clicked.connect(self.clear_meal)
        btn_layout.addWidget(self.replace_btn)
        btn_layout.addWidget(self.clear_btn)
        layout.addLayout(btn_layout)
        
        self.setStyleSheet("""
            MealItem {
                background-color: #f8f9fa;
                border: 1px dashed #dee2e6;
                border-radius: 6px;
                min-height: 80px;
            }
            MealItem:hover {
                background-color: #e9ecef;
                border-color: #adb5bd;
            }
        """)
        
        if self.recipe_data:
            self.set_recipe(self.recipe_data)
        
    def set_recipe(self, recipe_data: Dict):
        """设置食谱数据"""
        self.recipe_data = recipe_data
        self.title_label.setText(recipe_data.get('title', '未知食谱'))
        self.title_label.setStyleSheet("color: #212529; font-weight: bold;")
        
        time = recipe_data.get('time', 0)
        difficulty = recipe_data.get('difficulty', '')
        detail_text = []
        if time > 0:
            detail_text.append(f"{time}分钟")
        if difficulty:
            detail_text.append(difficulty)
        self.detail_label.setText(" | ".join(detail_text))
        
        self.setStyleSheet("""
            MealItem {
                background-color: #e3f2fd;
                border: 1px solid #90caf9;
                border-radius: 6px;
                min-height: 80px;
            }
            MealItem:hover {
                background-color: #bbdefb;
                border-color: #64b5f6;
            }
        """)
        
    def clear_meal(self):
        """清除当前餐食"""
        self.recipe_data = None
        self.title_label.setText("+ 添加食谱")
        self.title_label.setStyleSheet("color: #888;")
        self.detail_label.setText("")
        self.setStyleSheet("""
            MealItem {
                background-color: #f8f9fa;
                border: 1px dashed #dee2e6;
                border-radius: 6px;
                min-height: 80px;
            }
            MealItem:hover {
                background-color: #e9ecef;
                border-color: #adb5bd;
            }
        """)
        
    def request_replace(self):
        """请求替换当前餐食"""
        self.mealReplaceRequested.emit(self.day, self.meal_type)
        
    def dragEnterEvent(self, event):
        if event.mimeData().hasText():
            event.acceptProposedAction()
            
    def dropEvent(self, event):
        recipe_title = event.mimeData().text()
        self.mealDropped.emit(recipe_title, self.day, self.meal_type)
        event.acceptProposedAction()
        
    def mousePressEvent(self, event):
        if self.recipe_data and event.button() == QtCore.Qt.LeftButton:
            drag = QtGui.QDrag(self)
            mime_data = QtCore.QMimeData()
            mime_data.setText(self.recipe_data.get('title', ''))
            drag.setMimeData(mime_data)
            drag.exec_(QtCore.Qt.MoveAction)

class MealPlanWidget(QtWidgets.QWidget):
    """每周膳食计划主面板"""
    
    DAYS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
    MEAL_TYPES = ["早餐", "午餐", "晚餐"]
    
    def __init__(self, db, gpt_client, parent=None):
        super().__init__(parent)
        self.db = db
        self.gpt = gpt_client
        self.meal_items = {}  # (day, meal_type) -> MealItem
        self.current_plan = {}  # 存储当前计划
        
        self.setup_ui()
        self.load_all_recipes()
        
    def setup_ui(self):
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(10)
        
        # 顶部控制区域
        top_controls = QtWidgets.QHBoxLayout()
        
        # 生成计划按钮
        self.generate_btn = QtWidgets.QPushButton("🎯 智能生成一周计划")
        self.generate_btn.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                font-weight: bold;
                padding: 10px 20px;
                border-radius: 6px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
        """)
        self.generate_btn.clicked.connect(self.generate_meal_plan)
        top_controls.addWidget(self.generate_btn)
        
        # 偏好设置
        pref_group = QtWidgets.QGroupBox("偏好设置")
        pref_layout = QtWidgets.QHBoxLayout(pref_group)
        
        pref_layout.addWidget(QtWidgets.QLabel("饮食类型:"))
        self.diet_type = QtWidgets.QComboBox()
        self.diet_type.addItems(["不限", "清淡", "素食", "高蛋白", "低碳水"])
        pref_layout.addWidget(self.diet_type)
        
        pref_layout.addWidget(QtWidgets.QLabel("时间限制:"))
        self.time_limit = QtWidgets.QComboBox()
        self.time_limit.addItems(["不限", "30分钟内", "1小时内"])
        pref_layout.addWidget(self.time_limit)
        
        top_controls.addWidget(pref_group)
        top_controls.addStretch()
        
        # 工具按钮
        self.ingredients_btn = QtWidgets.QPushButton("📋 整合食材清单")
        self.ingredients_btn.clicked.connect(self.generate_shopping_list)
        self.nutrition_btn = QtWidgets.QPushButton("📊 营养评估")
        self.nutrition_btn.clicked.connect(self.analyze_nutrition)
        self.clear_btn = QtWidgets.QPushButton("🗑️ 清空计划")
        self.clear_btn.clicked.connect(self.clear_plan)
        
        top_controls.addWidget(self.ingredients_btn)
        top_controls.addWidget(self.nutrition_btn)
        top_controls.addWidget(self.clear_btn)
        
        main_layout.addLayout(top_controls)
        
        # 食谱选择区域（可拖拽）
        recipe_group = QtWidgets.QGroupBox("可用食谱（拖拽到计划中）")
        recipe_layout = QtWidgets.QHBoxLayout(recipe_group)
        
        self.recipe_list_widget = QtWidgets.QListWidget()
        self.recipe_list_widget.setDragEnabled(True)
        self.recipe_list_widget.setStyleSheet("""
            QListWidget::item {
                padding: 8px;
                border-bottom: 1px solid #eee;
            }
            QListWidget::item:hover {
                background-color: #e3f2fd;
            }
        """)
        recipe_layout.addWidget(self.recipe_list_widget)
        
        # 添加自定义食谱按钮
        add_custom_btn = QtWidgets.QPushButton("+ 自定义食谱")
        add_custom_btn.clicked.connect(self.add_custom_recipe)
        recipe_layout.addWidget(add_custom_btn)
        
        main_layout.addWidget(recipe_group)
        
        # 每周计划表格
        plan_group = QtWidgets.QGroupBox("每周膳食计划")
        plan_layout = QtWidgets.QGridLayout(plan_group)
        plan_layout.setSpacing(8)
        
        # 添加表头
        for col, day in enumerate(self.DAYS):
            label = QtWidgets.QLabel(f"<b>{day}</b>")
            label.setAlignment(QtCore.Qt.AlignCenter)
            label.setStyleSheet("""
                background-color: #1976D2;
                color: white;
                padding: 8px;
                border-radius: 4px;
            """)
            plan_layout.addWidget(label, 0, col + 1)
            
        for row, meal_type in enumerate(self.MEAL_TYPES):
            label = QtWidgets.QLabel(f"<b>{meal_type}</b>")
            label.setAlignment(QtCore.Qt.AlignCenter)
            label.setStyleSheet("""
                background-color: #424242;
                color: white;
                padding: 8px;
                border-radius: 4px;
                min-width: 60px;
            """)
            plan_layout.addWidget(label, row + 1, 0)
        
        # 创建餐食项
        for row, meal_type in enumerate(self.MEAL_TYPES):
            for col, day in enumerate(self.DAYS):
                meal_item = MealItem(col, meal_type)
                meal_item.mealDropped.connect(self.on_meal_dropped)
                meal_item.mealReplaceRequested.connect(self.on_replace_requested)
                self.meal_items[(col, meal_type)] = meal_item
                plan_layout.addWidget(meal_item, row + 1, col + 1)
                
        main_layout.addWidget(plan_group)
        
    def load_all_recipes(self):
        """加载所有食谱到拖拽列表"""
        self.recipe_list_widget.clear()
        recipes = self.db.get_all_recipes()
        self.recipe_cache = {r['title']: r for r in recipes}
        
        for recipe in recipes:
            item = QtWidgets.QListWidgetItem(f"{recipe['title']} ({recipe.get('time', 0)}分钟)")
            item.setData(QtCore.Qt.UserRole, recipe)
            self.recipe_list_widget.addItem(item)
            
    def on_meal_dropped(self, recipe_title: str, day: int, meal_type: str):
        """处理食谱拖拽到餐食项"""
        if recipe_title in self.recipe_cache:
            recipe = self.recipe_cache[recipe_title]
            self.meal_items[(day, meal_type)].set_recipe(recipe)
            self.current_plan[(day, meal_type)] = recipe
            
    def on_replace_requested(self, day: int, meal_type: str):
        """处理替换请求 - 随机选择一个新食谱"""
        available_recipes = list(self.recipe_cache.values())
        if available_recipes:
            # 尝试选择不同的食谱
            current = self.current_plan.get((day, meal_type))
            candidates = [r for r in available_recipes if r != current]
            if not candidates:
                candidates = available_recipes
            new_recipe = random.choice(candidates)
            self.meal_items[(day, meal_type)].set_recipe(new_recipe)
            self.current_plan[(day, meal_type)] = new_recipe
            
    def generate_meal_plan(self):
        """智能生成一周膳食计划"""
        recipes = list(self.recipe_cache.values())
        if not recipes:
            QtWidgets.QMessageBox.warning(self, "提示", "没有可用的食谱，请先添加食谱！")
            return
            
        # 根据偏好筛选食谱
        filtered = self._filter_recipes_by_preferences(recipes)
        
        # 生成计划
        progress = QtWidgets.QProgressDialog("正在生成膳食计划...", "取消", 0, 21, self)
        progress.setWindowModality(QtCore.Qt.WindowModal)
        progress.show()
        
        count = 0
        for day in range(7):
            for meal_type in self.MEAL_TYPES:
                if progress.wasCanceled():
                    break
                    
                # 随机选择食谱，尽量保证多样性
                candidates = filtered.copy()
                # 同一天尽量不重复
                day_recipes = [self.current_plan.get((day, mt)) for mt in self.MEAL_TYPES if (day, mt) in self.current_plan]
                candidates = [r for r in candidates if r not in day_recipes]
                if not candidates:
                    candidates = filtered
                    
                recipe = random.choice(candidates)
                self.meal_items[(day, meal_type)].set_recipe(recipe)
                self.current_plan[(day, meal_type)] = recipe
                
                count += 1
                progress.setValue(count)
                
        progress.setValue(21)
        QtWidgets.QMessageBox.information(self, "完成", "一周膳食计划已生成！")
        
    def _filter_recipes_by_preferences(self, recipes: List[Dict]) -> List[Dict]:
        """根据偏好筛选食谱"""
        filtered = recipes.copy()
        
        # 时间限制筛选
        time_pref = self.time_limit.currentText()
        if time_pref == "30分钟内":
            filtered = [r for r in filtered if r.get('time', 60) <= 30]
        elif time_pref == "1小时内":
            filtered = [r for r in filtered if r.get('time', 60) <= 60]
            
        if not filtered:
            filtered = recipes  # 如果筛选后为空，使用全部
            
        return filtered
        
    def generate_shopping_list(self):
        """生成整合后的食材清单"""
        all_ingredients = []
        for (day, meal_type), recipe in self.current_plan.items():
            if recipe and 'ingredients' in recipe:
                all_ingredients.extend(recipe['ingredients'])
                
        # 去重（简单处理）
        unique_ingredients = list(dict.fromkeys(all_ingredients))  # 保持顺序
        
        if not unique_ingredients:
            QtWidgets.QMessageBox.information(self, "提示", "当前计划中没有食材！")
            return
            
        # 显示食材清单
        dlg = ShoppingListDialog(unique_ingredients, self.db, self)
        dlg.exec_()
        
    def analyze_nutrition(self):
        """营养均衡性评估"""
        if not self.current_plan:
            QtWidgets.QMessageBox.information(self, "提示", "请先生成或添加膳食计划！")
            return
            
        # 简单的营养评估逻辑
        recipes = [r for r in self.current_plan.values() if r]
        
        # 统计各类食材出现频率
        ingredient_types = {
            '蛋白质': ['鸡肉', '猪肉', '牛肉', '鱼', '虾', '蛋', '豆腐', '牛奶'],
            '蔬菜': ['白菜', '青菜', '番茄', '黄瓜', '胡萝卜', '西兰花', '蘑菇', '辣椒'],
            '主食': ['米', '面', '饭', '面包', '土豆'],
            '水果': ['苹果', '香蕉', '橙', '水果']
        }
        
        counts = {k: 0 for k in ingredient_types.keys()}
        
        for recipe in recipes:
            ings = [i.lower() for i in recipe.get('ingredients', [])]
            for category, keywords in ingredient_types.items():
                if any(k.lower() in ''.join(ings) for k in keywords):
                    counts[category] += 1
                    
        total = len(recipes)
        if total == 0:
            QtWidgets.QMessageBox.information(self, "营养评估", "没有可分析的餐食！")
            return
            
        # 生成报告
        report = ["📊 营养均衡评估报告\n", "=" * 30]
        
        for category, count in counts.items():
            percentage = (count / total) * 100
            status = "✅ 充足" if percentage >= 30 else "⚠️ 建议增加"
            report.append(f"{category}: {count}次 ({percentage:.0f}%) - {status}")
            
        # 整体评价
        avg = sum(counts.values()) / (len(counts) * total) * 100
        report.append("\n" + "=" * 30)
        if avg >= 40:
            report.append("🌟 整体评价：营养均衡！")
        elif avg >= 25:
            report.append("👍 整体评价：基本均衡，可以更丰富")
        else:
            report.append("💡 整体评价：建议增加食材多样性")
            
        QtWidgets.QMessageBox.information(self, "营养评估", "\n".join(report))
        
    def clear_plan(self):
        """清空当前计划"""
        reply = QtWidgets.QMessageBox.question(self, "确认", "确定要清空所有膳食计划吗？",
                                               QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No)
        if reply == QtWidgets.QMessageBox.Yes:
            for meal_item in self.meal_items.values():
                meal_item.clear_meal()
            self.current_plan.clear()
            
    def add_custom_recipe(self):
        """添加自定义食谱"""
        title, ok = QtWidgets.QInputDialog.getText(self, "自定义食谱", "请输入食谱名称:")
        if ok and title:
            custom_recipe = {
                'title': title,
                'ingredients': ['自定义食材1', '自定义食材2'],
                'steps': ['步骤1', '步骤2'],
                'time': 30,
                'difficulty': '简单'
            }
            # 问用户要添加到哪个餐位
            day, ok1 = QtWidgets.QInputDialog.getInt(self, "选择日期", "请输入周几 (0=周一, 6=周日):", 0, 0, 6)
            if ok1:
                meal_types = ["早餐", "午餐", "晚餐"]
                meal_type, ok2 = QtWidgets.QInputDialog.getItem(self, "选择餐次", "请选择餐次:", meal_types, 0, False)
                if ok2:
                    self.meal_items[(day, meal_type)].set_recipe(custom_recipe)
                    self.current_plan[(day, meal_type)] = custom_recipe

class ShoppingListDialog(QtWidgets.QDialog):
    """食材清单对话框"""
    
    def __init__(self, ingredients: List[str], db, parent=None):
        super().__init__(parent)
        self.ingredients = ingredients
        self.db = db
        self.setWindowTitle("整合食材清单")
        self.setMinimumSize(400, 500)
        self.setup_ui()
        
    def setup_ui(self):
        layout = QtWidgets.QVBoxLayout(self)
        
        # 食材列表
        self.list_widget = QtWidgets.QListWidget()
        self.list_widget.setSelectionMode(QtWidgets.QAbstractItemView.MultiSelection)
        
        for ing in self.ingredients:
            item = QtWidgets.QListWidgetItem(ing)
            item.setFlags(item.flags() | QtCore.Qt.ItemIsUserCheckable)
            item.setCheckState(QtCore.Qt.Unchecked)
            self.list_widget.addItem(item)
            
        layout.addWidget(self.list_widget)
        
        # 按钮区域
        btn_layout = QtWidgets.QHBoxLayout()
        
        select_all_btn = QtWidgets.QPushButton("全选")
        select_all_btn.clicked.connect(self.select_all)
        add_grocery_btn = QtWidgets.QPushButton("添加到购物清单")
        add_grocery_btn.clicked.connect(self.add_to_grocery)
        export_btn = QtWidgets.QPushButton("导出文本")
        export_btn.clicked.connect(self.export_list)
        
        btn_layout.addWidget(select_all_btn)
        btn_layout.addWidget(add_grocery_btn)
        btn_layout.addWidget(export_btn)
        btn_layout.addStretch()
        
        close_btn = QtWidgets.QPushButton("关闭")
        close_btn.clicked.connect(self.accept)
        btn_layout.addWidget(close_btn)
        
        layout.addLayout(btn_layout)
        
    def select_all(self):
        """全选/取消全选"""
        all_checked = all(self.list_widget.item(i).checkState() == QtCore.Qt.Checked 
                         for i in range(self.list_widget.count()))
        new_state = QtCore.Qt.Unchecked if all_checked else QtCore.Qt.Checked
        
        for i in range(self.list_widget.count()):
            self.list_widget.item(i).setCheckState(new_state)
            
    def add_to_grocery(self):
        """添加选中的食材到购物清单"""
        added = []
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            if item.checkState() == QtCore.Qt.Checked:
                self.db.add_grocery_item(item.text())
                added.append(item.text())
                
        if added:
            QtWidgets.QMessageBox.information(self, "成功", f"已添加 {len(added)} 项到购物清单！")
        else:
            QtWidgets.QMessageBox.information(self, "提示", "请先选择要添加的食材！")
            
    def export_list(self):
        """导出生成文本文件"""
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "保存食材清单", "shopping_list.txt", "文本文件 (*.txt)")
        if path:
            with open(path, 'w', encoding='utf-8') as f:
                f.write("食材采购清单\n")
                f.write("=" * 30 + "\n")
                for ing in self.ingredients:
                    f.write(f"□ {ing}\n")
            QtWidgets.QMessageBox.information(self, "成功", f"清单已保存到：{path}")
