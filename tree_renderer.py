from graphviz import Digraph
import json
from pathlib import Path
import textwrap

class ExpertSystemTreeRenderer:
    def __init__(self, data_path: str | Path | None = None, cache_dir: str | Path | None = None):
        self.base_dir = Path(__file__).parent
        self.data_path = Path(data_path) if data_path else self.base_dir / "expert_system.json"
        self.cache_dir = Path(cache_dir) if cache_dir else self.base_dir / "cache"
        self.output_path = self.cache_dir / "expert_system_tree.png"

    def load_data(self):
        """Загружает актуальные данные из JSON-файла экспертной системы."""
        if not self.data_path.exists():
            raise FileNotFoundError(f"Файл базы знаний не найден: {self.data_path}")

        with open(self.data_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        return (
            data.get("questions_text", {}),
            data,
            data.get("result_meta", {})
        )

    def _wrap_text(self, text, width=15):
        """Разбивает длинный текст на короткие строки для вертикальной ориентации узлов."""
        return '\n'.join(textwrap.wrap(str(text), width=width))

    def _build_graph(self, questions_text: dict, full_data: dict, result_meta: dict):
        """Создает максимально компактный в ширину объект Graphviz Digraph с каскадным смещением и скругленными узлами."""
        dot = Digraph(comment='Manga Advisor Decision Tree')

        # Глобальные настройки компактности
        dot.attr(rankdir='TB')
        dot.attr(nodesep='0.15')
        dot.attr(ranksep='0.3')
        dot.attr(concentrate='false')
        dot.attr(dpi='300')
        dot.attr(splines='polyline')

        # Стили узлов
        dot.attr('node', shape='box', style='rounded,filled',
                 fontname='Arial', fontsize='9', margin='0.05,0.02')

        # Стили для ребер
        dot.attr('edge', fontname='Arial', fontsize='7', color='#666666', arrowsize='0.4')

        QUESTION_COLOR = '#E1F5FE' # Светло-голубой
        RESULT_COLOR = '#C8E6C9'   # Светло-зеленый

        visited_nodes = set()
        result_nodes_created = set()

        def walk(node_id, depth=0):
            if node_id in visited_nodes:
                return
            visited_nodes.add(node_id)

            q_label = self._wrap_text(questions_text.get(node_id, node_id), width=15)
            dot.node(node_id, q_label, fillcolor=QUESTION_COLOR)

            transitions = full_data.get(node_id, {})

            for i, (answer, next_step) in enumerate(transitions.items()):
                short_answer = self._wrap_text(answer, width=12)

                # Каскадный эффект для компактности
                if i % 2 == 1:
                    spacer_id = f"spacer_{node_id}_{next_step}_{i}"
                    dot.node(spacer_id, label="", style='invis', width='0.01', height='0.01')
                    dot.edge(node_id, spacer_id, label=short_answer, arrowhead='none')
                    dot.edge(spacer_id, next_step)
                else:
                    dot.edge(node_id, next_step, label=short_answer)

                if next_step in questions_text:
                    walk(next_step, depth + 1)
                else:
                    res_info = result_meta.get(next_step, {})
                    res_title = res_info.get("title", next_step)
                    wrapped_res = self._wrap_text(res_title, width=20)

                    if next_step not in result_nodes_created:
                        dot.node(next_step, wrapped_res, fillcolor=RESULT_COLOR,
                                 shape='box', style='rounded,filled', fontsize='8')
                        result_nodes_created.add(next_step)

        start_node = "q_1"
        if start_node in questions_text:
            walk(start_node)
        else:
            first_qs = list(questions_text.keys())
            if first_qs: walk(first_qs[0])

        return dot

    def ensure_tree_image(self) -> Path:
        """Генерирует компактное изображение дерева."""
        self.cache_dir.mkdir(parents=True, exist_ok=True)

        questions_text, full_data, result_meta = self.load_data()
        dot = self._build_graph(questions_text, full_data, result_meta)

        output_base = self.output_path.with_suffix("")
        try:
            rendered_path = dot.render(str(output_base), format='png', cleanup=True)
            return Path(rendered_path)
        except Exception as e:
            print(f"Ошибка рендеринга: {e}")
            raise

def run_app():
    renderer = ExpertSystemTreeRenderer()
    try:
        path = renderer.ensure_tree_image()
        print(f"Каскадное дерево со скругленными углами сохранено: {path}")
    except Exception as e:
        print(f"Ошибка: {e}")

if __name__ == "__main__":
    run_app()