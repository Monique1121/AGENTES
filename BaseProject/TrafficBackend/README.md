# Traffic Backend: simulación de tráfico con Mesa

Simulación multiagente de vehículos que transitan por una ciudad, hecha con
[Mesa](https://mesa.readthedocs.io/) y expuesta al frontend WebGL con un
servidor Flask.

**Regla de este proyecto:** el código del profe **no se modifica**, solo se le
**agregan** cosas. Todo lo agregado está marcado con `# --- Added`. La única
línea del profe que se quitó es el `pass` de `Car.step()`, que era el espacio
para implementar el movimiento.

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
    └── model.py            # CityModel: carga el mapa, rutas y autos
```

## El mapa

Cada caracter de `2025_base.txt` se convierte en un agente:

| Caracter | Agente | Significado |
|---|---|---|
| `>` `<` `^` `v` | `Road` | Calle con su sentido (derecha, izquierda, arriba, abajo) |
| `S` | `Traffic_Light` | Semáforo que empieza en rojo y cambia cada 15 steps |
| `s` | `Traffic_Light` | Semáforo que empieza en verde y cambia cada 7 steps |
| `#` | `Obstacle` | Edificio |
| `D` | `Destination` | Destino de los autos |

La fila 0 del archivo es la parte de arriba del mapa (`y = height - 1`).

## Agentes

Todo en la ciudad es un agente.

- **Road**: guarda la dirección de la calle. Los autos solo pueden avanzar en ese sentido. *(sin cambios)*
- **Obstacle**: edificios. *(sin cambios)*
- **Destination**: puntos a donde van los autos. *(sin cambios)*
- **Traffic_Light**: el cambio de color es el **original del profe**: cambia cada `timeToChange`
  steps (15 para `S`, 7 para `s`). Solo se le agregó el atributo `direction` (la dirección de la
  calle que controla), que asigna el modelo.
- **Car**: se le agregaron destino, ruta, dirección y contador de espera. En cada step:
  1. Mira la siguiente celda de su ruta.
  2. Espera si ahí hay otro auto (no hay choques) o si el semáforo está en rojo.
  3. No entra a un semáforo si la celda de salida está ocupada, para no bloquear el cruce.
  4. Si lleva 3 steps atorado, recalcula su ruta evitando celdas ocupadas (congestión).
  5. Al llegar a su destino se quita de la simulación.

## Modelo (`CityModel`)

Lo que hace el profe se queda igual: lee `mapDictionary.json` y `2025_base.txt`, crea los
agentes y en cada `step()` llama `self.agents.shuffle_do("step")`. Se agregó:

- **Dirección de semáforos**: cada semáforo toma la dirección de las calles vecinas en línea con él.
- **Grafo de calles** (`nx.DiGraph`): cada celda de calle, semáforo o destino es un nodo. Un
  auto puede moverse a una celda vecina si no va hacia atrás respecto a su calle y no entra a
  una calle en sentido contrario. Avanzar cuesta 1 y cambiar de carril o dar vuelta cuesta 1.3.
  A los destinos solo se puede entrar.
- **Rutas**: A* de networkx (`nx.astar_path`) con distancia Manhattan como heurística.
- **Destinos alcanzables**: BFS desde cada esquina (igual que en la actividad A3).
- **Puntos de inicio**: las 4 esquinas del mapa. Desde las 4 se puede llegar a los 26 destinos.
- **Aparición de autos**: al iniciar y cada 10 steps (`spawn_every`) se agrega un auto en cada
  esquina libre, con un destino al azar.
- **Fin de la simulación**: si en un turno de aparición no cabe ningún auto, `running = False`
  y `step()` ya no hace nada.

## Cómo correrlo

Siempre desde la carpeta `TrafficBackend` (el código del profe abre los archivos con rutas relativas):

```bash
conda activate tc2008b
cd BaseProject/TrafficBackend
```

### Prueba rápida en consola

```bash
python3 -c "from traffic_base.model import CityModel; m=CityModel(4); [m.step() for _ in range(200)]; print('step', m.steps, 'autos', len(m.cars), 'creados', m.cars_spawned, 'llegaron', m.cars_arrived, 'corriendo', m.running)"
```

Resultado esperado: `step 200 autos 25 creados 84 llegaron 59 corriendo True`.

### Servidor Flask

```bash
python3 city_server.py
```

Escucha en http://localhost:8585. Siempre llama primero a `/init`.

## Endpoints

| Ruta | Método | Respuesta | Origen |
|---|---|---|---|
| `/init` | GET o POST | Crea el modelo | Profe |
| `/update` | GET | Avanza un step. Regresa `currentStep` y `running` | Profe (+ `running`) |
| `/getAgents` | GET | Autos: `id`, `x`, `y`, `z` | Profe |
| `/getObstacles` | GET | Edificios: `id`, `x`, `y`, `z` | Profe |
| `/getCars` | GET | Autos con `direction` (para orientar el modelo 3D) | Agregado |
| `/getRoads` | GET | Calles: `id`, `x`, `y`, `z`, `direction` | Agregado |
| `/getTrafficLights` | GET | Semáforos: `id`, `x`, `y`, `z`, `direction`, `state` (`true` = verde) | Agregado |
| `/getDestinations` | GET | Destinos: `id`, `x`, `y`, `z` | Agregado |
| `/getStats` | GET | `step`, `running`, `cars`, `spawned`, `arrived`, `width`, `height` | Agregado |

Las coordenadas se mandan en 3D: `x` es la columna, `z` es la fila de Mesa y `y` vale 1.

## Código agregado

Abajo está, literal, todo el código que se agregó respecto al código base del profe (commit `a626d79`).
Las líneas con `+` son las agregadas. La única línea con `-` es el `pass` de `Car.step()`.

Para verlo en la terminal: `git diff a626d79 -- BaseProject/TrafficBackend`

### `traffic_base/agent.py`

```diff
@@ -1,5 +1,16 @@
 from mesa.discrete_space import CellAgent, FixedAgent
 
+# --- Added: vector (dx, dy) for each street direction. In the grid, y grows
+# upwards (row 0 of the map file is the top row, y = height - 1).
+DIRECTIONS = {
+    "Up": (0, 1),
+    "Down": (0, -1),
+    "Right": (1, 0),
+    "Left": (-1, 0),
+}
+
+OPPOSITE = {"Up": "Down", "Down": "Up", "Left": "Right", "Right": "Left"}
+
 class Car(CellAgent):
     """
     Agent that moves randomly.
@@ -13,12 +24,77 @@ class Car(CellAgent):
         """
         super().__init__(model)
         self.cell = cell
+        # --- Added: the model assigns the destination right after creating the car
+        self.destination = None
+        self.direction = model.cell_direction(cell.coordinate)
+        self.route = []          # Coordinates still to visit
+        self.waiting = 0         # Consecutive steps without moving
+        self.arrived = False
 
     def step(self):
         """ 
         Determines the new direction it will take, and then moves
         """
-        pass
+        # --- Added: movement of the car
+        if self.arrived or self.destination is None:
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
+            if self.waiting % self.PATIENCE == 0:
+                self.compute_route(avoid_traffic=True)
+
+    # --- Added: steps a car tolerates being stuck before looking for another route
+    PATIENCE = 3
+
+    # --- Added
+    def compute_route(self, avoid_traffic=False):
+        """Ask the model for a path to the destination (A* over the street graph)."""
+        path = self.model.find_route(
+            self.cell.coordinate, self.destination.cell.coordinate, avoid_traffic
+        )
+        # The first element of the path is the current cell
+        self.route = path[1:] if path else []
+
+    # --- Added
+    def can_enter(self, coord):
+        """Checks whether the car can move into the cell at coord this step:
+        no other car there, and if it is a traffic light it must be green and
+        the cell after it must be free (so the car never blocks a crossing)."""
+        cell = self.model.grid[coord]
+
+        if any(isinstance(a, Car) for a in cell.agents):
+            return False
+
+        light = next((a for a in cell.agents if isinstance(a, Traffic_Light)), None)
+        if light is not None:
+            if not light.state:
+                return False
+            if len(self.route) > 1:
+                after = self.model.grid[self.route[1]]
+                if any(isinstance(a, Car) for a in after.agents):
+                    return False
+        return True
 
 class Traffic_Light(FixedAgent):
     """
@@ -37,6 +113,8 @@ class Traffic_Light(FixedAgent):
         self.cell = cell
         self.state = state
         self.timeToChange = timeToChange
+        # --- Added: direction of the street it controls (assigned by the model)
+        self.direction = None
 
     def step(self):
         """ 
```

### `traffic_base/model.py`

```diff
@@ -2,6 +2,9 @@ from mesa import Model
 from mesa.discrete_space import OrthogonalMooreGrid
 from .agent import *
 import json
+# --- Added
+import networkx as nx
+from collections import deque
 
 
 class CityModel(Model):
@@ -22,6 +25,11 @@ class CityModel(Model):
 
         self.num_agents = N
         self.traffic_lights = []
+        # --- Added
+        self.destinations = []
+        self.spawn_every = 10      # Steps between each new group of cars
+        self.cars_spawned = 0
+        self.cars_arrived = 0
 
         # Load the map file. The map file is a text file where each character represents an agent.
         with open("city_files/2025_base.txt") as baseFile:
@@ -56,9 +64,175 @@ class CityModel(Model):
 
                     elif col == "D":
                         agent = Destination(self, cell)
+                        self.destinations.append(agent)  # --- Added
+
+        # --- Added: each traffic light takes the direction of the street it is on
+        for light in self.traffic_lights:
+            light.direction = self.infer_light_direction(light.cell.coordinate)
+
+        # --- Added: directed graph of the streets used by the cars to find their routes
+        self.graph = self.build_graph()
+
+        # --- Added: starting points, the four corners of the map
+        self.spawn_points = [
+            (0, 0),
+            (self.width - 1, 0),
+            (0, self.height - 1),
+            (self.width - 1, self.height - 1),
+        ]
+        # Cells reachable from each starting point (BFS, computed once)
+        self.reachable = {p: self.reachable_from(p) for p in self.spawn_points}
 
         self.running = True
+        self.spawn_cars()  # --- Added: first cars
 
     def step(self):
         """Advance the model by one step."""
+        # --- Added: the simulation stops when no more cars can be added
+        if not self.running:
+            return
         self.agents.shuffle_do("step")
+
+        # --- Added: new cars every spawn_every steps
+        if self.steps % self.spawn_every == 0:
+            self.spawn_cars()
+
+    # ------------------------------------------------------------------
+    # --- Added: everything below
+    # ------------------------------------------------------------------
+
+    def agent_at(self, coord, klass):
+        """Agent of the given class at coord (None if there is none)."""
+        if not (0 <= coord[0] < self.width and 0 <= coord[1] < self.height):
+            return None
+        return next((a for a in self.grid[coord].agents if isinstance(a, klass)), None)
+
+    def cell_direction(self, coord):
+        """Direction of the road or traffic light at coord (None for other cells)."""
+        agent = self.agent_at(coord, Road) or self.agent_at(coord, Traffic_Light)
+        return agent.direction if agent else None
+
+    def infer_light_direction(self, coord):
+        """A light controls the street it sits on: look at the neighbouring roads
+        in line with it (left/right for horizontal streets, up/down for vertical)."""
+        x, y = coord
+        votes = {}
+        for dx, dy in DIRECTIONS.values():
+            road = self.agent_at((x + dx, y + dy), Road)
+            if road is None:
+                continue
+            rdx, rdy = DIRECTIONS[road.direction]
+            if rdx * dx != 0 or rdy * dy != 0:
+                votes[road.direction] = votes.get(road.direction, 0) + 1
+        if votes:
+            return max(votes, key=votes.get)
+        for dx, dy in DIRECTIONS.values():
+            road = self.agent_at((x + dx, y + dy), Road)
+            if road:
+                return road.direction
+        return "Left"
+
+    def build_graph(self):
+        """
+        Nodes are road, traffic light and destination cells. A car can move to
+        an orthogonal neighbour when:
+          - it does not move backwards with respect to its current street, and
+          - it does not enter a street against that street's direction.
+        Moving forward costs 1, changing lane / turning costs 1.3.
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
+                if self.agent_at(target, Destination):
+                    G.add_edge(coord, target, weight=1)
+                    continue
+                target_dir = self.cell_direction(target)
+                if target_dir is None or target_dir == OPPOSITE[name]:
+                    continue
+                G.add_edge(coord, target, weight=1 if name == direction else 1.3)
+        return G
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
+    def find_route(self, start, goal, avoid_traffic=False):
+        """A* over the street graph (networkx). With avoid_traffic, cells
+        occupied by cars cost more so the car looks for a less congested path."""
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
+    def move_direction(self, current, nxt, previous):
+        """Direction of the move current -> nxt (used to orient the car)."""
+        delta = (nxt[0] - current[0], nxt[1] - current[1])
+        for name, vec in DIRECTIONS.items():
+            if vec == delta:
+                return name
+        return previous
+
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
+            reachable = [d for d in self.destinations if d.cell.coordinate in self.reachable[coord]]
+            if not reachable:
+                continue
+            car = Car(self, cell)
+            car.destination = self.random.choice(reachable)
+            car.compute_route()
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
```

### `city_server.py`

```diff
@@ -121,6 +121,88 @@ def getObstacles():
             return jsonify({"message": "Error with obstacle positions"}), 500
 
 
+# --- Added: helper to send the information of the fixed agents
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
+# --- Added: cars with their position and direction (to orient the 3D model)
+@app.route("/getCars", methods=["GET"])
+@cross_origin()
+def getCars():
+    try:
+        return jsonify({"positions": fixedAgentsInfo(Car, lambda a: {"direction": a.direction})})
+    except Exception as e:
+        print(e)
+        return jsonify({"message": "Error with car positions"}), 500
+
+
+# --- Added: roads and their direction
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
+# --- Added: traffic lights, their direction and state (True = green)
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
+# --- Added: destinations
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
+# --- Added: statistics of the simulation and size of the map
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
@@ -135,6 +217,7 @@ def updateModel():
                 {
                     "message": f"Model updated to step {currentStep}.",
                     "currentStep": currentStep,
+                    "running": cityModel.running,  # --- Added
                 }
             )
         except Exception as e:
```
