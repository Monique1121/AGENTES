from mesa import Model
from mesa.discrete_space import OrthogonalMooreGrid
from .agent import *
import json
# --- Added
import networkx as nx
from collections import deque


class CityModel(Model):
    """
    Creates a model based on a city map.

    Args:
        N: Number of agents in the simulation
        seed: Random seed for the model
    """

    def __init__(self, N, seed=42):

        super().__init__(seed=seed)

        # Load the map dictionary. The dictionary maps the characters in the map file to the corresponding agent.
        dataDictionary = json.load(open("city_files/mapDictionary.json"))

        self.num_agents = N
        self.traffic_lights = []
        # --- Added
        self.destinations = []
        self.spawn_every = 10      # Steps between each new group of cars
        self.cars_spawned = 0
        self.cars_arrived = 0

        # Load the map file. The map file is a text file where each character represents an agent.
        with open("city_files/2025_base.txt") as baseFile:
            lines = baseFile.readlines()
            self.width = len(lines[0].strip())
            self.height = len(lines)

            self.grid = OrthogonalMooreGrid(
                [self.width, self.height], capacity=100, torus=False
            )

            # Goes through each character in the map file and creates the corresponding agent.
            for r, row in enumerate(lines):
                for c, col in enumerate(row.strip()):

                    cell = self.grid[(c, self.height - r - 1)]

                    if col in ["v", "^", ">", "<"]:
                        agent = Road(self, cell, dataDictionary[col])

                    elif col in ["S", "s"]:
                        agent = Traffic_Light(
                            self,
                            cell,
                            False if col == "S" else True,
                            int(dataDictionary[col]),
                        )
                        self.traffic_lights.append(agent)

                    elif col == "#":
                        agent = Obstacle(self, cell)

                    elif col == "D":
                        agent = Destination(self, cell)
                        self.destinations.append(agent)  # --- Added

        # --- Added: each traffic light takes the direction of the street it is on
        for light in self.traffic_lights:
            light.direction = self.infer_light_direction(light.cell.coordinate)

        # --- Added: directed graph of the streets used by the cars to find their routes
        self.graph = self.build_graph()

        # --- Added: starting points, the four corners of the map
        self.spawn_points = [
            (0, 0),
            (self.width - 1, 0),
            (0, self.height - 1),
            (self.width - 1, self.height - 1),
        ]
        # Cells reachable from each starting point (BFS, computed once)
        self.reachable = {p: self.reachable_from(p) for p in self.spawn_points}

        self.running = True
        self.spawn_cars()  # --- Added: first cars

    def step(self):
        """Advance the model by one step."""
        # --- Added: the simulation stops when no more cars can be added
        if not self.running:
            return
        self.agents.shuffle_do("step")

        # --- Added: new cars every spawn_every steps
        if self.steps % self.spawn_every == 0:
            self.spawn_cars()

    # ------------------------------------------------------------------
    # --- Added: everything below
    # ------------------------------------------------------------------

    def agent_at(self, coord, klass):
        """Agent of the given class at coord (None if there is none)."""
        if not (0 <= coord[0] < self.width and 0 <= coord[1] < self.height):
            return None
        return next((a for a in self.grid[coord].agents if isinstance(a, klass)), None)

    def cell_direction(self, coord):
        """Direction of the road or traffic light at coord (None for other cells)."""
        agent = self.agent_at(coord, Road) or self.agent_at(coord, Traffic_Light)
        return agent.direction if agent else None

    def infer_light_direction(self, coord):
        """A light controls the street it sits on: look at the neighbouring roads
        in line with it (left/right for horizontal streets, up/down for vertical)."""
        x, y = coord
        votes = {}
        for dx, dy in DIRECTIONS.values():
            road = self.agent_at((x + dx, y + dy), Road)
            if road is None:
                continue
            rdx, rdy = DIRECTIONS[road.direction]
            if rdx * dx != 0 or rdy * dy != 0:
                votes[road.direction] = votes.get(road.direction, 0) + 1
        if votes:
            return max(votes, key=votes.get)
        for dx, dy in DIRECTIONS.values():
            road = self.agent_at((x + dx, y + dy), Road)
            if road:
                return road.direction
        return "Left"

    def build_graph(self):
        """
        Nodes are road, traffic light and destination cells. A car can move to
        an orthogonal neighbour when:
          - it does not move backwards with respect to its current street, and
          - it does not enter a street against that street's direction.
        Moving forward costs 1, changing lane / turning costs 1.3.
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
                if self.agent_at(target, Destination):
                    G.add_edge(coord, target, weight=1)
                    continue
                target_dir = self.cell_direction(target)
                if target_dir is None or target_dir == OPPOSITE[name]:
                    continue
                G.add_edge(coord, target, weight=1 if name == direction else 1.3)
        return G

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

    def find_route(self, start, goal, avoid_traffic=False):
        """A* over the street graph (networkx). With avoid_traffic, cells
        occupied by cars cost more so the car looks for a less congested path."""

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

    def move_direction(self, current, nxt, previous):
        """Direction of the move current -> nxt (used to orient the car)."""
        delta = (nxt[0] - current[0], nxt[1] - current[1])
        for name, vec in DIRECTIONS.items():
            if vec == delta:
                return name
        return previous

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
            reachable = [d for d in self.destinations if d.cell.coordinate in self.reachable[coord]]
            if not reachable:
                continue
            car = Car(self, cell)
            car.destination = self.random.choice(reachable)
            car.compute_route()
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
