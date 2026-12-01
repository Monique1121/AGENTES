from mesa import Model
from mesa.discrete_space import OrthogonalMooreGrid
from .agent import *
import json
import numpy

MOVES = {"Up": (0, 1),
         "Down": (0, -1),
         "Left": (-1, 0),
         "Right": (1, 0)}

OPPOSITE = {"Up": "Down",
            "Down": "Up",
            "Left": "Right",
            "Right": "Left"}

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

        for light in self.traffic_lights:
            light.direction = light_direction(light)
        self.S = self.build_S()
        self.running = True

    def step(self):
        """Advance the model by one step."""
        self.agents.shuffle_do("step")

    def build_S(self):
        n = self.width * self.height
        S = numpy.zeros((n, n))

        for cell in self.grid.all_cells:
            d = get_direction(cell)
            if d is None:
                continue
            u = numpy.ravel_multi_index(cell.coordinate, (self.width, self.height))

            for m in MOVES:
                if m == OPPOSITE[d]:
                    continue
                if MOVES[m] not in cell.connections:
                    continue
                v_cell = cell.connections[MOVES[m]]
                v = numpy.ravel_multi_index(v_cell.coordinate, (self.width, self.height))
                if any(isinstance(a, Destination) for a in v_cell.agents):
                    S[u, v] = 1
                v_dir = get_direction(v_cell)
                if v_dir is not None and v_dir != OPPOSITE[m]:
                    S[u, v] = 1

        return S

def get_road(cell):
    for agent in cell.agents:
        if isinstance(agent, Road):
            return agent
    return None

def light_direction(light):

    for offset in [(-1, 0), (1, 0)]:
        if offset in light.cell.connections:
            road = get_road(light.cell.connections[offset])
            if road is not None and road.direction in ["Left", "Right"]:
                return road.direction

    for offset in [(0, -1), (0, 1)]:
        if offset in light.cell.connections:
            road = get_road(light.cell.connections[offset])
            if road is not None and road.direction in ["Up", "Down"]:
                return road.direction

def get_direction(cell):
    for agent in cell.agents:
        if isinstance(agent, Road) or isinstance(agent, Traffic_Light):
            return agent.direction
    return None