from mesa import Model
from mesa.discrete_space import OrthogonalMooreGrid
from .agent import *
import json
import os
import networkx as nx
from collections import deque

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CITY_DIR = os.path.join(BASE_DIR, "city_files")


class CityModel(Model):
    """
    Creates a model based on a city map.

    Every element of the map is an agent: roads (which give the direction of
    the street), buildings (obstacles), traffic lights, destinations and cars.

    Args:
        N: Number of cars added at each spawn (max 4, one per corner)
        seed: Random seed for the model
        map_file: Name of the map inside city_files/
        spawn_every: Steps between each new group of cars
    """

    def __init__(self, N=4, seed=42, map_file="2025_base.txt", spawn_every=10):

        super().__init__(seed=seed)

        # Load the map dictionary. The dictionary maps the characters in the map file to the corresponding agent.
        with open(os.path.join(CITY_DIR, "mapDictionary.json")) as f:
            dataDictionary = json.load(f)

        self.num_agents = N
        self.spawn_every = spawn_every
        self.traffic_lights = []
        self.destinations = []
        self.cars_spawned = 0
        self.cars_arrived = 0

        # Load the map file. The map file is a text file where each character represents an agent.
        with open(os.path.join(CITY_DIR, map_file)) as baseFile:
            lines = [line.rstrip("\n") for line in baseFile if line.strip()]
            self.width = len(lines[0].strip())
            self.height = len(lines)

            self.grid = OrthogonalMooreGrid(
                [self.width, self.height], capacity=100, torus=False, random=self.random
            )

            # Goes through each character in the map file and creates the corresponding agent.
            for r, row in enumerate(lines):
                for c, col in enumerate(row.strip()):

                    cell = self.grid[(c, self.height - r - 1)]

                    if col in ["v", "^", ">", "<"]:
                        Road(self, cell, dataDictionary[col])

                    elif col in ["S", "s"]:
                        agent = Traffic_Light(
                            self,
                            cell,
                            False if col == "S" else True,
                            int(dataDictionary[col]),
                        )
                        self.traffic_lights.append(agent)

                    elif col == "#":
                        Obstacle(self, cell)

                    elif col == "D":
                        self.destinations.append(Destination(self, cell))

        # Each traffic light takes the direction of the street it is on
        for light in self.traffic_lights:
            light.direction = self._infer_light_direction(light.cell.coordinate)

        # Duration (in steps) of the green phase for each axis, taken from the dictionary
        self.phase_duration = {"vertical": 0, "horizontal": 0}
        for light in self.traffic_lights:
            self.phase_duration[light.axis] = max(
                self.phase_duration[light.axis], light.timeToChange
            )
        for light in self.traffic_lights:
            light.step()

        # Directed graph of the streets used by the cars to find their routes
        self.graph = self._build_graph()

        # Starting points: the four corners of the map
        self.spawn_points = [
            (0, 0),
            (self.width - 1, 0),
            (0, self.height - 1),
            (self.width - 1, self.height - 1),
        ]

        # Cells reachable from each starting point (computed once)
        self.reachable = {p: self.reachable_from(p) for p in self.spawn_points}

        self.running = True
        self.spawn_cars()

    # ----------------------------------------------------------------- helpers
    def _agent_at(self, coord, klass):
        if not (0 <= coord[0] < self.width and 0 <= coord[1] < self.height):
            return None
        return next((a for a in self.grid[coord].agents if isinstance(a, klass)), None)

    def cell_direction(self, coord):
        """Direction of the road or traffic light at coord (None for other cells)."""
        agent = self._agent_at(coord, Road) or self._agent_at(coord, Traffic_Light)
        return agent.direction if agent else None

    def _infer_light_direction(self, coord):
        """A light controls the street it sits on: look at the neighbouring roads
        in line with it (left/right for horizontal streets, up/down for vertical)."""
        x, y = coord
        votes = {}
        for name, (dx, dy) in DIRECTIONS.items():
            road = self._agent_at((x + dx, y + dy), Road)
            if road is None:
                continue
            # Only roads that flow along the same axis as the neighbour position count
            if DIRECTIONS[road.direction][0] * dx != 0 or DIRECTIONS[road.direction][1] * dy != 0:
                votes[road.direction] = votes.get(road.direction, 0) + 1
        if votes:
            return max(votes, key=votes.get)
        # Fallback: copy any neighbouring road
        for dx, dy in DIRECTIONS.values():
            road = self._agent_at((x + dx, y + dy), Road)
            if road:
                return road.direction
        return "Left"

    def _build_graph(self):
        """
        Nodes are road, traffic light and destination cells. A car can move to
        an orthogonal neighbour when:
          - it does not move backwards with respect to its current street, and
          - it does not enter a street against that street's direction.
        Moving forward costs 1, changing lane / turning costs a bit more.
        Destinations only receive edges (a car never drives through one).
        """
        G = nx.DiGraph()
        for cell in self.grid.all_cells:
            coord = cell.coordinate
            direction = self.cell_direction(coord)
            if direction is None:
                continue
            x, y = coord
            for name, (dx, dy) in DIRECTIONS.items():
                target = (x + dx, y + dy)
                if name == OPPOSITE[direction]:
                    continue
                if self._agent_at(target, Destination):
                    G.add_edge(coord, target, weight=1)
                    continue
                target_dir = self.cell_direction(target)
                if target_dir is None or target_dir == OPPOSITE[name]:
                    continue
                G.add_edge(coord, target, weight=1 if name == direction else 1.3)
        return G

    def move_direction(self, current, nxt, previous):
        """Direction of the move current -> nxt (used to orient the car)."""
        delta = (nxt[0] - current[0], nxt[1] - current[1])
        for name, vec in DIRECTIONS.items():
            if vec == delta:
                return name
        return previous

    def find_route(self, start, goal, avoid_traffic=False):
        """A* over the street graph (networkx). With avoid_traffic, cells
        occupied by cars cost more so the car looks for a less congested path.
        Returns the list of coordinates from start to goal ([] if unreachable)."""

        def heuristic(a, b):
            # Manhattan distance
            return abs(a[0] - b[0]) + abs(a[1] - b[1])

        def weight(u, v, data):
            w = data["weight"]
            if avoid_traffic and any(isinstance(a, Car) for a in self.grid[v].agents):
                w += 5
            return w

        try:
            return nx.astar_path(self.graph, start, goal, heuristic=heuristic, weight=weight)
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            return []

    def reachable_from(self, start):
        """Set of cells that can be reached from start (BFS over the graph)."""
        if start not in self.graph:
            return set()
        seen = {start}
        queue = deque([start])
        while queue:
            node = queue.popleft()
            for nxt in self.graph.successors(node):
                if nxt not in seen:
                    seen.add(nxt)
                    queue.append(nxt)
        return seen

    def light_phase(self):
        """Which axis has green right now. Vertical and horizontal alternate."""
        v = self.phase_duration["vertical"]
        h = self.phase_duration["horizontal"]
        if v + h == 0:
            return "horizontal"
        t = self.steps % (v + h)
        return "vertical" if t < v else "horizontal"

    # ------------------------------------------------------------------- cars
    def spawn_cars(self):
        """Adds up to N cars, one per free corner, each with a random reachable
        destination. Stops the simulation if no car could be added."""
        added = 0
        corners = list(self.spawn_points)
        self.random.shuffle(corners)
        for coord in corners:
            if added >= self.num_agents:
                break
            cell = self.grid[coord]
            if any(isinstance(a, Car) for a in cell.agents):
                continue
            reachable = [
                d for d in self.destinations
                if d.cell.coordinate in self.reachable[coord]
            ]
            if not reachable:
                continue
            Car(self, cell, self.random.choice(reachable))
            added += 1
            self.cars_spawned += 1

        if added == 0:
            self.running = False
        return added

    def car_arrived(self, car):
        """Removes a car that reached its destination."""
        self.cars_arrived += 1
        car.cell = None
        car.remove()

    @property
    def cars(self):
        return list(self.agents_by_type.get(Car, []))

    def step(self):
        """Advance the model by one step."""
        # 1. Lights change first so every car sees the same state
        self.agents_by_type[Traffic_Light].do("step")
        # 2. Cars move in random order
        if Car in self.agents_by_type:
            self.agents_by_type[Car].shuffle_do("step")
        # 3. New cars every spawn_every steps
        if self.steps % self.spawn_every == 0:
            self.spawn_cars()
