"""Независимые от Pygame правила: удобны для объяснения и тестирования."""
from collections import Counter
from dataclasses import dataclass

COLORS = ('r', 'b', 'g')

@dataclass
class MoveResult:
    kind: str
    color: str = ''

class World:
    def __init__(self, level):
        self.rows = level['map']
        self.width, self.height = len(self.rows[0]), len(self.rows)
        if any(len(row) != self.width for row in self.rows):
            raise ValueError('Строки карты должны иметь одинаковую длину')
        self.keys, self.doors, self.gems, self.spikes = {}, {}, set(), set()
        starts, exits = [], []
        for y, row in enumerate(self.rows):
            for x, cell in enumerate(row):
                p = (x, y)
                if cell == 'S': starts.append(p)
                elif cell == 'E': exits.append(p)
                elif cell in 'rbg': self.keys[p] = cell
                elif cell in 'RBG': self.doors[p] = cell.lower()
                elif cell == '*': self.gems.add(p)
                elif cell == '^': self.spikes.add(p)
        if len(starts) != 1 or len(exits) != 1:
            raise ValueError('Нужны ровно один S и один E')
        self.start, self.exit = starts[0], exits[0]
        self.pos, self.color = self.start, 'r'
        self.inventory = Counter()
        self.total_gems, self.collected = len(self.gems), 0
        self.opened = 0
        self.barriers = {tuple(v["pos"]): v["color"] for v in level.get("barriers", [])}
        self.switches = {tuple(v["pos"]): v["color"] for v in level.get("switches", [])}
        self.gates = {tuple(v["pos"]): v["color"] for v in level.get("gates", [])}
        self.switch_ids = {tuple(v['pos']): v.get('id', v['color']) for v in level.get('switches', [])}
        self.gate_ids = {tuple(v['pos']): v.get('id', v['color']) for v in level.get('gates', [])}
        self.boxes = {tuple(v['pos']): v['color'] for v in level.get('boxes', [])}
        self.plates = {tuple(v['pos']): v['color'] for v in level.get('plates', [])}
        self.pressure_gates = {tuple(v['pos']): tuple(v['plate']) for v in level.get('pressure_gates', [])}
        self.activated = set()
        self.won = False

    def switch(self):
        next_color = COLORS[(COLORS.index(self.color) + 1) % 3]
        if self.pos in self.barriers and self.barriers[self.pos] != next_color:
            return self.color
        self.color = next_color
        return self.color

    def pressure_open(self, p):
        plate = self.pressure_gates.get(p)
        return plate is None or self.boxes.get(plate) == self.plates.get(plate)

    def wall(self, p):
        x, y = p
        return not (0 <= x < self.width and 0 <= y < self.height) or self.rows[y][x] == '#'

    def move(self, dx, dy):
        """Один шаг по сетке. Ключ расходуется при открытии двери."""
        if self.won or abs(dx) + abs(dy) != 1:
            return MoveResult('blocked')
        p = (self.pos[0] + dx, self.pos[1] + dy)
        if self.wall(p): return MoveResult('wall')
        if p in self.barriers and self.barriers[p] != self.color:
            return MoveResult('wrong_color', self.barriers[p])
        if p in self.gates and self.gate_ids[p] not in self.activated:
            return MoveResult('gate')
        if not self.pressure_open(p): return MoveResult('pressure')
        if p in self.boxes:
            color = self.boxes[p]
            if color != self.color: return MoveResult('wrong_color', color)
            destination = (p[0]+dx, p[1]+dy)
            if (self.wall(destination) or destination in self.boxes or destination in self.doors
                or destination in self.keys or destination in self.gems or destination == self.exit
                or destination in self.switches or destination in self.spikes
                or (destination in self.barriers and self.barriers[destination] != color)
                or (destination in self.gates and self.gate_ids[destination] not in self.activated)
                or not self.pressure_open(destination)):
                return MoveResult('box_blocked')
            del self.boxes[p]
            self.boxes[destination] = color
        result = MoveResult('step')
        if p in self.doors:
            color = self.doors[p]
            if self.color != color: return MoveResult('wrong_color', color)
            if self.inventory[color] < 1: return MoveResult('need_key', color)
            self.inventory[color] -= 1
            del self.doors[p]
            self.opened += 1
            result = MoveResult('door', color)
        self.pos = p
        if self.switches.get(p) == self.color:
            self.activated.add(self.switch_ids[p])
        if p in self.spikes: return MoveResult('death')
        if p in self.keys:
            color = self.keys[p]
            if self.color == color:
                self.inventory[color] += 1
                del self.keys[p]
                result = MoveResult('key', color)
            else: result = MoveResult('key_color', color)
        if p in self.gems:
            self.gems.remove(p)
            self.collected += 1
            result = MoveResult('gem')
        if p == self.exit:
            self.won = True
            result = MoveResult('win')
        return result

    def collect_here(self):
        """После смены цвета ключ под ногами подбирается без лишнего шага."""
        if self.switches.get(self.pos) == self.color:
            self.activated.add(self.switch_ids[self.pos])
        if self.keys.get(self.pos) == self.color:
            del self.keys[self.pos]
            self.inventory[self.color] += 1
            return MoveResult('key', self.color)
        return MoveResult('switch')
