from mesa import Model
from mesa.discrete_space import OrthogonalMooreGrid
from .agent import *
import json
import numpy
import random

# Hecho con apoyo de IA: rutas fijas de los camiones.
# Cada ruta es una lista de esquinas (x, y); route_cells() rellena las celdas entre ellas.
# 0: horizontal (amarilla), 1: vertical (verde), 2: mezcla (azul)
NUM_ROUTES = 3
SPAWN_EVERY = 10 #Cada cuántos pasos se crean carros nuevos (si hay espacio en las esquinas)
TRUCKS_PER_ROUTE = [1, 1, 1] 
ROUTES = [
    [(1, 24), (1, 20), (34, 20), (34, 24)],                    
    [(12, 35), (12, 1), (16, 1), (16, 35)],                     
    [(1, 35), (1, 6), (34, 6), (34, 24), (16, 24), (16, 35)],   
]

# Cuánto cambia (x, y) al moverse en cada dirección, y cuál es la dirección contraria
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

    def __init__(self, N, seed=42, trucks_per_route=TRUCKS_PER_ROUTE):

        super().__init__(seed=seed)

        # Load the map dictionary. The dictionary maps the characters in the map file to the corresponding agent.
        dataDictionary = json.load(open("city_files/mapDictionary.json"))

        self.num_agents = N
        self.destinations = []
        self.spawned = 0     # carros creados
        self.arrived = 0
        self.traffic_lights = []
        self.trucks_per_route = trucks_per_route

        # Load the map file. The map file is a text file where each character represents an agent.
        with open("city_files/2026_base.txt") as baseFile:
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
                        self.destinations.append(agent)

        for light in self.traffic_lights:
            light.direction = light_direction(light)

        # Matriz de adyacencia S: S[u, v] = 1 si un carro puede pasar de la celda u a la v.
        # Matriz de costos D: 1 si sigue derecho, 3 si da vuelta.
        self.S = self.build_S()
        self.running = True
        self.spawn_trucks()
        self.spawn_cars()

    def step(self):
        """Advance the model by one step."""
        self.agents.shuffle_do("step")
        if self.steps % SPAWN_EVERY == 0:
            self.spawn_cars()

    def build_S(self):
        n = self.width * self.height
        S = numpy.zeros((n, n))
        D = numpy.zeros((n, n))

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

                if S[u, v] == 1:
                    if m == d:
                        D[u, v] = 1
                    else:
                        D[u, v] = 3

        self.D = D
        return S
    
    def spawn_cars(self):
        corners = [(0, 0), (self.width - 1, 0), (0, self.height - 1), (self.width - 1, self.height - 1)]
        added = 0

        for corner in corners:
            cell = self.grid[corner]
            if any(isinstance(a, Car) for a in cell.agents):                       # ¿ya hay un carro ahí? (igual que en agent.py)
                continue

            car = Car(self, cell)
            start = numpy.ravel_multi_index(corner, (self.width, self.height))

            path = []
            while len(path) == 0:
                destination = self.random.choice(self.destinations)
                goal = numpy.ravel_multi_index(destination.cell.coordinate, (self.width, self.height))                # número de la celda del destino
                path = a_star(self.S, self.D, start, goal, self.width, self.height)

            car.goal = destination.cell
            car.route = []
            for i in path[1:]:            # [1:] porque el primero es donde ya está
                car.route.append(self.grid[numpy.unravel_index(i, (self.width, self.height))])     # convertir el número i en celda

            added += 1
            self.spawned += 1

        if added == 0:
            self.running = False

    # Calcula la ruta de una celda a otra con A*.
    # Si avoid_traffic es True, las celdas con carros o camiones cuestan más.
    # aleatorio: le suma un poco de azar al costo (por ahora no se usa).
    def find_route(self, cell, goal_cell, avoid_traffic=False, aleatorio=False):
        start = numpy.ravel_multi_index(cell.coordinate, (self.width, self.height))
        goal = numpy.ravel_multi_index(goal_cell.coordinate, (self.width, self.height))

        ocupadas = []
        if avoid_traffic:
            for a in self.agents:
                if isinstance(a, Car):          # carros y camiones (Truck hereda de Car)
                    ocupadas.append(numpy.ravel_multi_index(a.cell.coordinate, (self.width, self.height)))

        path = a_star(self.S, self.D, start, goal, self.width, self.height, ocupadas, aleatorio)
        

        route = []                                      
        for i in path[1:]:                              
            route.append(self.grid[numpy.unravel_index(i, (self.width, self.height))])
        return route

    # Hecho con apoyo de IA: rellena las celdas entre cada esquina y la siguiente
    # (la última se une con la primera para cerrar la vuelta)
    def route_cells(self, esquinas):
    # Rellena las celdas entre cada esquina y la siguiente (la última se une con la primera)
        celdas = []
        for i in range(len(esquinas)):
            x, y = esquinas[i]
            x2, y2 = esquinas[(i + 1) % len(esquinas)]

            # Hacia dónde hay que avanzar (solo cambia x o solo cambia y)
            dx = 0
            dy = 0
            if x2 > x:
                dx = 1
            elif x2 < x:
                dx = -1
            if y2 > y:
                dy = 1
            elif y2 < y:
                dy = -1

            while (x, y) != (x2, y2):
                celdas.append(self.grid[(x, y)])
                x = x + dx
                y = y + dy
        return celdas

    # Hecho con apoyo de IA: crea los camiones de cada ruta, repartidos a lo largo de ella
    def spawn_trucks(self):
        for r in range(NUM_ROUTES):
            celdas = self.route_cells(ROUTES[r])
            cantidad = self.trucks_per_route[r]

            for t in range(cantidad):
                # Repartir los camiones a lo largo de la ruta para que no salgan juntos
                inicio = t * len(celdas) // cantidad

                # Si ya hay un vehículo ahí, lo recorremos una celda
                while any(isinstance(a, Car) for a in celdas[inicio].agents):
                    inicio = (inicio + 1) % len(celdas)

                # La vuelta empieza en la celda siguiente a donde nace y termina donde nació
                vuelta = []
                for k in range(1, len(celdas) + 1):
                    vuelta.append(celdas[(inicio + k) % len(celdas)])

                Truck(self, celdas[inicio], vuelta, r)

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

def a_star(S, D, start, goal, width, height, ocupadas=[], aleatorio=False):
    n = S.shape[0]
    INF = 1e9

    # H: distancia Manhattan de cada celda a la meta
    gx, gy = numpy.unravel_index(goal, (width, height))
    H = []
    for i in range(n):
        x, y = numpy.unravel_index(i, (width, height))
        H.append(abs(x - gx) + abs(y - gy))

    g = [INF] * n
    visited = [False] * n
    parent = [-1] * n
    g[start] = 0

    while True:
        # Escoger el nodo no visitado con menor g + H
        u = -1
        for i in range(n):
            if not visited[i] and g[i] != INF:
                if u == -1 or g[i] + H[i] < g[u] + H[u]:
                    u = i

        if u == -1:
            return []          # no hay camino
        if u == goal:
            break
        visited[u] = True

        # Actualizar vecinos
        for v in numpy.nonzero(S[u])[0]:
            costo = D[u, v]
            if aleatorio:
                costo = D[u, v] + random.random() * 0.5
            if v in ocupadas:          # celda con carro: cuesta más
                costo = 5
            if g[u] + costo < g[v]:
                g[v] = g[u] + costo
                parent[v] = u

    # Reconstruir el camino con parent
    path = []
    x = goal
    while x != -1:
        path.append(x)
        x = parent[x]
    path.reverse()
    return path