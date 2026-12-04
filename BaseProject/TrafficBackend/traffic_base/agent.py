from mesa.discrete_space import CellAgent, FixedAgent
PACIENCIA = 3 # Cuántos pasos espera un carro antes de buscar otra ruta
PROB_PASARSE_ALTO = 0.2 # Probabilidad de que un carro se pase el alto
# Nombre de cada movimiento
MOVES_NOMBRE = {(0, 1): "Up", (0, -1): "Down", (-1, 0): "Left", (1, 0): "Right"}

class Car(CellAgent):
    """
    Car that follows its A* route to its destination.
    """
    def __init__(self, model, cell):
        """
        Creates a new random agent.
        Args:
            model: Model reference for the agent
            cell: The initial position of the agent
        """
        super().__init__(model)
        self.cell = cell
        self.goal = None
        self.route = []
        self.direction = "Left"
        self.waiting = 0
        for a in self.cell.agents:
            if isinstance(a, Road) or isinstance(a, Traffic_Light):
                self.direction = a.direction

    def step(self):
        """
        Subsumption architecture (4 layers, see the report):
        each step the car either recalculates its route, waits, moves or arrives.
        """
        # Sin ruta, busca una nueva
        if len(self.route) == 0:
            return

        siguiente = self.route[0]

        if any(isinstance(a, Car) for a in siguiente.agents):
            self.waiting += 1
            # Capa 1: paciencia. Si lleva 3 steps esperando, busca otra ruta
            if self.waiting >= PACIENCIA:
                self.buscar_otra_ruta()
                self.waiting = 0
            return

        # Capa 2: no pasarse el rojo (el camión a veces sí se lo pasa)
        for a in siguiente.agents:
            if isinstance(a, Traffic_Light) and a.state == False and not self.se_pasa_el_alto():
                return
        
        # Capa 3: seguir la ruta. Avanza a la siguiente celda
        x0, y0 = self.cell.coordinate
        x1, y1 = siguiente.coordinate
        movimiento = MOVES_NOMBRE[(x1 - x0, y1 - y0)]
        
        self.waiting = 0
        self.cell = siguiente
        self.route.pop(0)

        # Si la calle nueva va en otra dirección, toma la dirección del movimiento
        # (así el frontend sabe hacia dónde girarlo)
        for a in self.cell.agents:
            if isinstance(a, Road) or isinstance(a, Traffic_Light):
                if a.direction != self.direction:
                    self.direction = movimiento

        # Capa 4: llegar. Si ya no le quedan celdas, llegó a su destino
        if len(self.route) == 0:
            self.arrive()

    def buscar_otra_ruta(self):
        nueva = self.model.find_route(self.cell, self.goal, True)
        if len(nueva) > 0:
            self.route = nueva

    def arrive(self):
        self.model.arrived += 1
        self.remove()

    def se_pasa_el_alto(self):
        return False

class Truck(Car):
    """
    Hecho con apoyo de IA.
    Camión que sigue una ruta fija dando vueltas.
    Nunca sale de la ciudad y no cambia su camino.
    """
    def __init__(self, model, cell, vuelta, route_number):
        super().__init__(model, cell)
        self.vuelta = vuelta              # todas las celdas de una vuelta a la ruta
        self.route_number = route_number  # 0, 1 o 2 (para saber de qué color pintarlo)
        self.route = self.vuelta.copy()   # la ruta que sigue en cada vuelta (se va vaciando a medida que avanza)

    def arrive(self):
        # Cuando termina la vuelta, empieza otra igual
        self.route = self.vuelta.copy()

    def buscar_otra_ruta(self):
        # El camión no se desvía: aunque se le acabe la paciencia, espera
        pass

    def se_pasa_el_alto(self):
        return self.random.random() < PROB_PASARSE_ALTO

class Traffic_Light(FixedAgent):
    """
    Traffic light. Where the traffic lights are in the grid.
    """
    def __init__(self, model, cell, state = False, timeToChange = 10):
        """
        Creates a new Traffic light.
        Args:
            model: Model reference for the agent
            cell: The initial position of the agent
            state: Whether the traffic light is green or red
            timeToChange: After how many step should the traffic light change color 
        """
        super().__init__(model)
        self.cell = cell
        self.state = state
        self.timeToChange = timeToChange
        self.direction = None

    def step(self):
        """ 
        To change the state (green or red) of the traffic light in case you consider the time to change of each traffic light.
        """
        if self.model.steps % self.timeToChange == 0:
            self.state = not self.state

class Destination(FixedAgent):
    """
    Destination agent. Where each car should go.
    """
    def __init__(self, model, cell):
        """
        Creates a new destination agent
        Args:
            model: Model reference for the agent
            cell: The initial position of the agent
        """
        super().__init__(model)
        self.cell = cell

class Obstacle(FixedAgent):
    """
    Obstacle agent. Just to add obstacles to the grid.
    """
    def __init__(self, model, cell):
        """
        Creates a new obstacle.
        
        Args:
            model: Model reference for the agent
            cell: The initial position of the agent
        """
        super().__init__(model)
        self.cell = cell

class Road(FixedAgent):
    """
    Road agent. Determines where the cars can move, and in which direction.
    """
    def __init__(self, model, cell, direction= "Left"):
        """
        Creates a new road.
        Args:
            model: Model reference for the agent
            cell: The initial position of the agent
        """
        super().__init__(model)
        self.cell = cell
        self.direction = direction
