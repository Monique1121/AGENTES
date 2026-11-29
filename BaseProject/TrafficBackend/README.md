# Traffic Backend: simulación de tráfico con Mesa

Simulación multiagente de vehículos que transitan por una ciudad, hecha con
[Mesa](https://mesa.readthedocs.io/) y expuesta al frontend WebGL con un
servidor Flask.

## Estructura

```
TrafficBackend/
├── city_server.py          # Servidor Flask (puerto 8585) que expone el modelo
├── requirements.txt
├── city_files/
│   ├── 2025_base.txt       # Mapa de la ciudad que se usa (36 x 35)
│   ├── 2021..2024_base.txt # Mapas de años anteriores (no se usan)
│   └── mapDictionary.json  # Significado de cada caracter del mapa
└── traffic_base/
    ├── agent.py            # Agentes: Car, Traffic_Light, Road, Obstacle, Destination
    └── model.py            # CityModel: carga el mapa, rutas, semáforos y autos
```

## El mapa

Cada caracter de `2025_base.txt` se convierte en un agente:

| Caracter | Agente | Significado |
|---|---|---|
| `>` `<` `^` `v` | `Road` | Calle con su sentido (derecha, izquierda, arriba, abajo) |
| `S` | `Traffic_Light` | Semáforo en calle vertical (verde 15 steps) |
| `s` | `Traffic_Light` | Semáforo en calle horizontal (verde 7 steps) |
| `#` | `Obstacle` | Edificio |
| `D` | `Destination` | Destino de los autos |

La fila 0 del archivo es la parte de arriba del mapa (`y = height - 1`).

## Agentes

Todo en la ciudad es un agente.

- **Road**: guarda la dirección de la calle. Los autos solo pueden avanzar en ese sentido.
- **Obstacle**: edificios. Los autos no pueden pasar por ellos.
- **Destination**: puntos a donde van los autos.
- **Traffic_Light**: toma la dirección de la calle donde está. Todos comparten
  el mismo reloj: los semáforos de calles verticales están en verde 15 steps y
  luego los de calles horizontales 7 steps (tiempos de `mapDictionary.json`).
  Nunca están en verde los dos ejes a la vez, así que no chocan autos que se cruzan.
- **Car**: tiene un destino y una ruta. En cada step:
  1. Mira la siguiente celda de su ruta.
  2. Espera si ahí hay otro auto (no hay choques) o si el semáforo está en rojo.
  3. No entra a un semáforo si la celda de salida está ocupada, para no bloquear el cruce.
  4. Si lleva 3 steps atorado, recalcula su ruta evitando celdas ocupadas (congestión).
  5. Al llegar a su destino se quita de la simulación.

## Modelo (`CityModel`)

- **Grafo de calles** (`nx.DiGraph`): cada celda de calle, semáforo o destino es un nodo. Un
  auto puede moverse a una celda vecina si no va hacia atrás respecto a su
  calle y no entra a una calle en sentido contrario. Avanzar cuesta 1 y
  cambiar de carril o dar vuelta cuesta 1.3. A los destinos solo se puede
  entrar, nunca se pasa a través de ellos.
- **Rutas**: A* de networkx (`nx.astar_path`) sobre un `nx.DiGraph`, con distancia Manhattan como heurística.
- **Puntos de inicio**: las 4 esquinas del mapa. Desde las 4 se puede llegar a los 26 destinos.
- **Aparición de autos**: al iniciar y cada 10 steps se agrega un auto en cada
  esquina libre, con un destino al azar.
- **Fin de la simulación**: si en un turno de aparición no cabe ningún auto en
  ninguna esquina, `running = False` y el servidor deja de avanzar.

Parámetros: `CityModel(N=4, seed=42, map_file="2025_base.txt", spawn_every=10)`,
donde `N` es el máximo de autos que se agregan por turno (uno por esquina).

## Cómo correrlo

Activa el entorno del curso:

```bash
conda activate tc2008b
cd BaseProject/TrafficBackend
```

### Prueba rápida en consola

```bash
python3 -c "from traffic_base.model import CityModel; m=CityModel(4); [m.step() for _ in range(200)]; print('step', m.steps, 'autos', len(m.cars), 'creados', m.cars_spawned, 'llegaron', m.cars_arrived, 'corriendo', m.running)"
```

Resultado esperado: `step 200 autos 23 creados 84 llegaron 61 corriendo True`.

### Servidor Flask

```bash
python3 city_server.py
```

Escucha en http://localhost:8585. Siempre llama primero a `/init`.

## Endpoints

| Ruta | Método | Respuesta |
|---|---|---|
| `/init` | GET o POST | Crea el modelo. Regresa `width` y `height` del mapa |
| `/update` | GET | Avanza un step (si la simulación sigue corriendo). Regresa `currentStep` y `running` |
| `/getAgents` | GET | Autos: `id`, `x`, `y`, `z`, `direction` |
| `/getObstacles` | GET | Edificios: `id`, `x`, `y`, `z` |
| `/getRoads` | GET | Calles: `id`, `x`, `y`, `z`, `direction` |
| `/getTrafficLights` | GET | Semáforos: `id`, `x`, `y`, `z`, `direction`, `state` (`true` = verde) |
| `/getDestinations` | GET | Destinos: `id`, `x`, `y`, `z` |
| `/getStats` | GET | `step`, `running`, `cars`, `spawned`, `arrived`, `width`, `height` |

Las coordenadas se mandan en 3D: `x` es la columna, `z` es la fila de Mesa y `y` vale 1.

## Pendiente

- Frontend 3D conectado a este servidor (modelos de auto, ruedas, semáforos y edificios, matrices de transformación y luces de semáforos).

## Código agregado

Abajo está, literal, todo el código que se agregó o cambió respecto al código base del profe (commit `a626d79`).
En cada bloque, las líneas con `+` son las que se agregaron y las líneas con `-` son las que se quitaron o reemplazaron. Las demás son contexto que ya existía.

Para verlo en la terminal: `git diff a626d79 -- BaseProject/TrafficBackend`

### `traffic_base/agent.py`

```diff
@@ -1,90 +1,162 @@
 from mesa.discrete_space import CellAgent, FixedAgent
 
+# Vector (dx, dy) for each street direction. In the grid, y grows upwards
+# (row 0 of the map file is the top row, y = height - 1).
+DIRECTIONS = {
+    "Up": (0, 1),
+    "Down": (0, -1),
+    "Right": (1, 0),
+    "Left": (-1, 0),
+}
+
+OPPOSITE = {"Up": "Down", "Down": "Up", "Left": "Right", "Right": "Left"}
+
+
 class Car(CellAgent):
     """
-    Agent that moves randomly.
+    Vehicle that drives from a starting point to a destination.
+
+    Each step the car:
+      1. Looks at the next cell of its route.
+      2. Waits if that cell has another car (no collisions) or a red light.
+      3. Recomputes its route if it has been stuck for a few steps (congestion).
+      4. Is removed from the simulation when it reaches its destination.
     """
-    def __init__(self, model, cell):
+
+    # Steps a car tolerates being stuck before looking for another route
+    PATIENCE = 3
+
+    def __init__(self, model, cell, destination):
         """
-        Creates a new random agent.
         Args:
             model: Model reference for the agent
-            cell: The initial position of the agent
+            cell: The initial position of the car
+            destination: Destination agent the car is going to
         """
         super().__init__(model)
         self.cell = cell
+        self.destination = destination
+        self.direction = model.cell_direction(cell.coordinate)
+        self.route = []          # List of coordinates still to visit
+        self.waiting = 0         # Consecutive steps without moving
+        self.arrived = False
+        self.compute_route()
+
+    # ------------------------------------------------------------------ route
+    def compute_route(self, avoid_traffic=False):
+        """Ask the model for a path to the destination (A* over the street graph)."""
+        path = self.model.find_route(
+            self.cell.coordinate, self.destination.cell.coordinate, avoid_traffic
+        )
+        # The first element of the path is the current cell
+        self.route = path[1:] if path else []
+
+    # ------------------------------------------------------------------- rules
+    def can_enter(self, coord):
+        """Checks whether the car can move into the cell at coord this step."""
+        cell = self.model.grid[coord]
+
+        if any(isinstance(a, Car) for a in cell.agents):
+            return False
+
+        light = next((a for a in cell.agents if isinstance(a, Traffic_Light)), None)
+        if light is not None:
+            # Entering a light: it must be green and the cell after it must be
+            # free, so the car never stays stopped in the middle of a crossing.
+            if not light.state:
+                return False
+            if len(self.route) > 1:
+                after = self.model.grid[self.route[1]]
+                if any(isinstance(a, Car) for a in after.agents):
+                    return False
+        return True
 
     def step(self):
-        """ 
-        Determines the new direction it will take, and then moves
-        """
-        pass
+        if self.arrived:
+            return
+
+        if not self.route:
+            self.compute_route()
+            if not self.route:
+                self.waiting += 1
+                return
+
+        next_coord = self.route[0]
+
+        if self.can_enter(next_coord):
+            current = self.cell.coordinate
+            self.cell = self.model.grid[next_coord]
+            self.route.pop(0)
+            self.waiting = 0
+            self.direction = self.model.move_direction(current, next_coord, self.direction)
+
+            if self.cell.coordinate == self.destination.cell.coordinate:
+                self.arrived = True
+                self.model.car_arrived(self)
+        else:
+            self.waiting += 1
+            # Congestion: if stuck for too long, look for a route that avoids
+            # the cells currently occupied by other cars.
+            if self.waiting >= self.PATIENCE and self.waiting % self.PATIENCE == 0:
+                self.compute_route(avoid_traffic=True)
+
 
 class Traffic_Light(FixedAgent):
     """
-    Traffic light. Where the traffic lights are in the grid.
+    Traffic light. It inherits the direction of the street where it is placed.
+
+    All lights share the same clock: lights that control vertical traffic and
+    lights that control horizontal traffic are never green at the same time,
+    so the cars on crossing streets can't collide.
     """
-    def __init__(self, model, cell, state = False, timeToChange = 10):
+
+    def __init__(self, model, cell, state=False, timeToChange=10, direction=None):
         """
-        Creates a new Traffic light.
         Args:
             model: Model reference for the agent
             cell: The initial position of the agent
-            state: Whether the traffic light is green or red
-            timeToChange: After how many step should the traffic light change color 
+            state: Whether the traffic light is green (True) or red (False)
+            timeToChange: Steps the light stays green during its phase
+            direction: Direction of the traffic the light controls
         """
         super().__init__(model)
         self.cell = cell
         self.state = state
         self.timeToChange = timeToChange
+        self.direction = direction
+
+    @property
+    def axis(self):
+        return "vertical" if self.direction in ("Up", "Down") else "horizontal"
 
     def step(self):
-        """ 
-        To change the state (green or red) of the traffic light in case you consider the time to change of each traffic light.
-        """
-        if self.model.steps % self.timeToChange == 0:
-            self.state = not self.state
+        """Green only while the model's current phase matches this light's axis."""
+        self.state = self.model.light_phase() == self.axis
+
 
 class Destination(FixedAgent):
     """
     Destination agent. Where each car should go.
     """
     def __init__(self, model, cell):
-        """
-        Creates a new destination agent
-        Args:
-            model: Model reference for the agent
-            cell: The initial position of the agent
-        """
         super().__init__(model)
         self.cell = cell
 
+
 class Obstacle(FixedAgent):
     """
-    Obstacle agent. Just to add obstacles to the grid.
+    Obstacle agent (buildings). Cars can't drive through them.
     """
     def __init__(self, model, cell):
-        """
-        Creates a new obstacle.
-        
-        Args:
-            model: Model reference for the agent
-            cell: The initial position of the agent
-        """
         super().__init__(model)
         self.cell = cell
 
+
 class Road(FixedAgent):
     """
     Road agent. Determines where the cars can move, and in which direction.
     """
-    def __init__(self, model, cell, direction= "Left"):
-        """
-        Creates a new road.
-        Args:
-            model: Model reference for the agent
-            cell: The initial position of the agent
-        """
+    def __init__(self, model, cell, direction="Left"):
         super().__init__(model)
         self.cell = cell
         self.direction = direction
```

### `traffic_base/model.py`

```diff
@@ -2,35 +2,51 @@ from mesa import Model
 from mesa.discrete_space import OrthogonalMooreGrid
 from .agent import *
 import json
+import os
+import networkx as nx
+from collections import deque
+
+BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
+CITY_DIR = os.path.join(BASE_DIR, "city_files")
 
 
 class CityModel(Model):
     """
     Creates a model based on a city map.
 
+    Every element of the map is an agent: roads (which give the direction of
+    the street), buildings (obstacles), traffic lights, destinations and cars.
+
     Args:
-        N: Number of agents in the simulation
+        N: Number of cars added at each spawn (max 4, one per corner)
         seed: Random seed for the model
+        map_file: Name of the map inside city_files/
+        spawn_every: Steps between each new group of cars
     """
 
-    def __init__(self, N, seed=42):
+    def __init__(self, N=4, seed=42, map_file="2025_base.txt", spawn_every=10):
 
         super().__init__(seed=seed)
 
         # Load the map dictionary. The dictionary maps the characters in the map file to the corresponding agent.
-        dataDictionary = json.load(open("city_files/mapDictionary.json"))
+        with open(os.path.join(CITY_DIR, "mapDictionary.json")) as f:
+            dataDictionary = json.load(f)
 
         self.num_agents = N
+        self.spawn_every = spawn_every
         self.traffic_lights = []
+        self.destinations = []
+        self.cars_spawned = 0
+        self.cars_arrived = 0
 
         # Load the map file. The map file is a text file where each character represents an agent.
-        with open("city_files/2025_base.txt") as baseFile:
-            lines = baseFile.readlines()
+        with open(os.path.join(CITY_DIR, map_file)) as baseFile:
+            lines = [line.rstrip("\n") for line in baseFile if line.strip()]
             self.width = len(lines[0].strip())
             self.height = len(lines)
 
             self.grid = OrthogonalMooreGrid(
-                [self.width, self.height], capacity=100, torus=False
+                [self.width, self.height], capacity=100, torus=False, random=self.random
             )
 
             # Goes through each character in the map file and creates the corresponding agent.
@@ -40,7 +56,7 @@ class CityModel(Model):
                     cell = self.grid[(c, self.height - r - 1)]
 
                     if col in ["v", "^", ">", "<"]:
-                        agent = Road(self, cell, dataDictionary[col])
+                        Road(self, cell, dataDictionary[col])
 
                     elif col in ["S", "s"]:
                         agent = Traffic_Light(
@@ -52,13 +68,197 @@ class CityModel(Model):
                         self.traffic_lights.append(agent)
 
                     elif col == "#":
-                        agent = Obstacle(self, cell)
+                        Obstacle(self, cell)
 
                     elif col == "D":
-                        agent = Destination(self, cell)
+                        self.destinations.append(Destination(self, cell))
+
+        # Each traffic light takes the direction of the street it is on
+        for light in self.traffic_lights:
+            light.direction = self._infer_light_direction(light.cell.coordinate)
+
+        # Duration (in steps) of the green phase for each axis, taken from the dictionary
+        self.phase_duration = {"vertical": 0, "horizontal": 0}
+        for light in self.traffic_lights:
+            self.phase_duration[light.axis] = max(
+                self.phase_duration[light.axis], light.timeToChange
+            )
+        for light in self.traffic_lights:
+            light.step()
+
+        # Directed graph of the streets used by the cars to find their routes
+        self.graph = self._build_graph()
+
+        # Starting points: the four corners of the map
+        self.spawn_points = [
+            (0, 0),
+            (self.width - 1, 0),
+            (0, self.height - 1),
+            (self.width - 1, self.height - 1),
+        ]
+
+        # Cells reachable from each starting point (computed once)
+        self.reachable = {p: self.reachable_from(p) for p in self.spawn_points}
 
         self.running = True
+        self.spawn_cars()
+
+    # ----------------------------------------------------------------- helpers
+    def _agent_at(self, coord, klass):
+        if not (0 <= coord[0] < self.width and 0 <= coord[1] < self.height):
+            return None
+        return next((a for a in self.grid[coord].agents if isinstance(a, klass)), None)
+
+    def cell_direction(self, coord):
+        """Direction of the road or traffic light at coord (None for other cells)."""
+        agent = self._agent_at(coord, Road) or self._agent_at(coord, Traffic_Light)
+        return agent.direction if agent else None
+
+    def _infer_light_direction(self, coord):
+        """A light controls the street it sits on: look at the neighbouring roads
+        in line with it (left/right for horizontal streets, up/down for vertical)."""
+        x, y = coord
+        votes = {}
+        for name, (dx, dy) in DIRECTIONS.items():
+            road = self._agent_at((x + dx, y + dy), Road)
+            if road is None:
+                continue
+            # Only roads that flow along the same axis as the neighbour position count
+            if DIRECTIONS[road.direction][0] * dx != 0 or DIRECTIONS[road.direction][1] * dy != 0:
+                votes[road.direction] = votes.get(road.direction, 0) + 1
+        if votes:
+            return max(votes, key=votes.get)
+        # Fallback: copy any neighbouring road
+        for dx, dy in DIRECTIONS.values():
+            road = self._agent_at((x + dx, y + dy), Road)
+            if road:
+                return road.direction
+        return "Left"
+
+    def _build_graph(self):
+        """
+        Nodes are road, traffic light and destination cells. A car can move to
+        an orthogonal neighbour when:
+          - it does not move backwards with respect to its current street, and
+          - it does not enter a street against that street's direction.
+        Moving forward costs 1, changing lane / turning costs a bit more.
+        Destinations only receive edges (a car never drives through one).
+        """
+        G = nx.DiGraph()
+        for cell in self.grid.all_cells:
+            coord = cell.coordinate
+            direction = self.cell_direction(coord)
+            if direction is None:
+                continue
+            x, y = coord
+            for name, (dx, dy) in DIRECTIONS.items():
+                target = (x + dx, y + dy)
+                if name == OPPOSITE[direction]:
+                    continue
+                if self._agent_at(target, Destination):
+                    G.add_edge(coord, target, weight=1)
+                    continue
+                target_dir = self.cell_direction(target)
+                if target_dir is None or target_dir == OPPOSITE[name]:
+                    continue
+                G.add_edge(coord, target, weight=1 if name == direction else 1.3)
+        return G
+
+    def move_direction(self, current, nxt, previous):
+        """Direction of the move current -> nxt (used to orient the car)."""
+        delta = (nxt[0] - current[0], nxt[1] - current[1])
+        for name, vec in DIRECTIONS.items():
+            if vec == delta:
+                return name
+        return previous
+
+    def find_route(self, start, goal, avoid_traffic=False):
+        """A* over the street graph (networkx). With avoid_traffic, cells
+        occupied by cars cost more so the car looks for a less congested path.
+        Returns the list of coordinates from start to goal ([] if unreachable)."""
+
+        def heuristic(a, b):
+            # Manhattan distance
+            return abs(a[0] - b[0]) + abs(a[1] - b[1])
+
+        def weight(u, v, data):
+            w = data["weight"]
+            if avoid_traffic and any(isinstance(a, Car) for a in self.grid[v].agents):
+                w += 5
+            return w
+
+        try:
+            return nx.astar_path(self.graph, start, goal, heuristic=heuristic, weight=weight)
+        except (nx.NetworkXNoPath, nx.NodeNotFound):
+            return []
+
+    def reachable_from(self, start):
+        """Set of cells that can be reached from start (BFS over the graph)."""
+        if start not in self.graph:
+            return set()
+        seen = {start}
+        queue = deque([start])
+        while queue:
+            node = queue.popleft()
+            for nxt in self.graph.successors(node):
+                if nxt not in seen:
+                    seen.add(nxt)
+                    queue.append(nxt)
+        return seen
+
+    def light_phase(self):
+        """Which axis has green right now. Vertical and horizontal alternate."""
+        v = self.phase_duration["vertical"]
+        h = self.phase_duration["horizontal"]
+        if v + h == 0:
+            return "horizontal"
+        t = self.steps % (v + h)
+        return "vertical" if t < v else "horizontal"
+
+    # ------------------------------------------------------------------- cars
+    def spawn_cars(self):
+        """Adds up to N cars, one per free corner, each with a random reachable
+        destination. Stops the simulation if no car could be added."""
+        added = 0
+        corners = list(self.spawn_points)
+        self.random.shuffle(corners)
+        for coord in corners:
+            if added >= self.num_agents:
+                break
+            cell = self.grid[coord]
+            if any(isinstance(a, Car) for a in cell.agents):
+                continue
+            reachable = [
+                d for d in self.destinations
+                if d.cell.coordinate in self.reachable[coord]
+            ]
+            if not reachable:
+                continue
+            Car(self, cell, self.random.choice(reachable))
+            added += 1
+            self.cars_spawned += 1
+
+        if added == 0:
+            self.running = False
+        return added
+
+    def car_arrived(self, car):
+        """Removes a car that reached its destination."""
+        self.cars_arrived += 1
+        car.cell = None
+        car.remove()
+
+    @property
+    def cars(self):
+        return list(self.agents_by_type.get(Car, []))
 
     def step(self):
         """Advance the model by one step."""
-        self.agents.shuffle_do("step")
+        # 1. Lights change first so every car sees the same state
+        self.agents_by_type[Traffic_Light].do("step")
+        # 2. Cars move in random order
+        if Car in self.agents_by_type:
+            self.agents_by_type[Car].shuffle_do("step")
+        # 3. New cars every spawn_every steps
+        if self.steps % self.spawn_every == 0:
+            self.spawn_cars()
```

### `city_server.py`

```diff
@@ -40,12 +40,17 @@ def initModel():
 
     print(f"Model parameters:{number_agents, width, height}")
 
-    # Create the model using the parameters sent by the application
+    # Create the model. The size of the city comes from the map file.
     cityModel = CityModel(number_agents)
+    width, height = cityModel.width, cityModel.height
 
     # Return a message to saying that the model was created successfully
     return jsonify(
-        {"message": f"Parameters recieved, model initiated.\nSize: {width}x{height}"}
+        {
+            "message": f"Parameters recieved, model initiated.\nSize: {width}x{height}",
+            "width": width,
+            "height": height,
+        }
     )
 
 
@@ -74,7 +79,13 @@ def getAgents():
             # print(f"AGENTS: {agents}")
 
             agentPositions = [
-                {"id": str(a.unique_id), "x": coordinate[0], "y": 1, "z": coordinate[1]}
+                {
+                    "id": str(a.unique_id),
+                    "x": coordinate[0],
+                    "y": 1,
+                    "z": coordinate[1],
+                    "direction": a.direction,
+                }
                 for (coordinate, a) in agents
             ]
             # print(f"AGENT POSITIONS: {agentPositions}")
@@ -121,6 +132,76 @@ def getObstacles():
             return jsonify({"message": "Error with obstacle positions"}), 500
 
 
+def fixedAgentsInfo(klass, extra=None):
+    """Returns a list with the id and position of every agent of the given
+    class. extra(agent) can add more fields (direction, state, ...)."""
+    info = []
+    for agent in cityModel.agents_by_type.get(klass, []):
+        x, z = agent.cell.coordinate
+        data = {"id": str(agent.unique_id), "x": x, "y": 1, "z": z}
+        if extra:
+            data.update(extra(agent))
+        info.append(data)
+    return info
+
+
+# This route will be used to get the roads and their direction
+@app.route("/getRoads", methods=["GET"])
+@cross_origin()
+def getRoads():
+    try:
+        return jsonify({"positions": fixedAgentsInfo(Road, lambda a: {"direction": a.direction})})
+    except Exception as e:
+        print(e)
+        return jsonify({"message": "Error with road positions"}), 500
+
+
+# This route will be used to get the traffic lights, their direction and state (True = green)
+@app.route("/getTrafficLights", methods=["GET"])
+@cross_origin()
+def getTrafficLights():
+    try:
+        return jsonify(
+            {
+                "positions": fixedAgentsInfo(
+                    Traffic_Light,
+                    lambda a: {"direction": a.direction, "state": a.state},
+                )
+            }
+        )
+    except Exception as e:
+        print(e)
+        return jsonify({"message": "Error with traffic light positions"}), 500
+
+
+# This route will be used to get the destinations
+@app.route("/getDestinations", methods=["GET"])
+@cross_origin()
+def getDestinations():
+    try:
+        return jsonify({"positions": fixedAgentsInfo(Destination)})
+    except Exception as e:
+        print(e)
+        return jsonify({"message": "Error with destination positions"}), 500
+
+
+# This route will be used to get the statistics of the simulation
+@app.route("/getStats", methods=["GET"])
+@cross_origin()
+def getStats():
+    return jsonify(
+        {
+            "step": currentStep,
+            "running": cityModel.running,
+            "cars": len(cityModel.cars),
+            "spawned": cityModel.cars_spawned,
+            "arrived": cityModel.cars_arrived,
+            "width": cityModel.width,
+            "height": cityModel.height,
+        }
+    )
+
+
 # This route will be used to update the model
 @app.route("/update", methods=["GET"])
 @cross_origin()
@@ -129,12 +210,15 @@ def updateModel():
     if request.method == "GET":
         try:
             # Update the model and return a message to WebGL saying that the model was updated successfully
-            cityModel.step()
-            currentStep += 1
+            # When no more cars can be added the simulation stops
+            if cityModel.running:
+                cityModel.step()
+                currentStep += 1
             return jsonify(
                 {
                     "message": f"Model updated to step {currentStep}.",
                     "currentStep": currentStep,
+                    "running": cityModel.running,
                 }
             )
         except Exception as e:
```
