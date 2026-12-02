from mesa.discrete_space import CellAgent, FixedAgent
PACIENCIA = 3

class Car(CellAgent):
    """
    Agent that moves randomly.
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
        self.destination = None
        self.route = []
        self.direction = "Left"
        self.waiting = 0
        for a in self.cell.agents:
            if isinstance(a, Road) or isinstance(a, Traffic_Light):
                self.direction = a.direction

    def step(self):
        """ 
        Determines the new direction it will take, and then moves
        """
        if len(self.route) == 0:
            return

        siguiente = self.route[0]

        if any(isinstance(a, Car) for a in siguiente.agents):
            self.waiting += 1
            if self.waiting >= PACIENCIA:
                nueva = self.model.find_route(self.cell, self.destination, True)
                if len(nueva) > 0:
                    self.route = nueva
                self.waiting = 0
            return

        for a in siguiente.agents:
            if isinstance(a, Traffic_Light) and a.state == False:
                return

        self.waiting = 0
        self.cell = siguiente
        self.route.pop(0)
        for a in self.cell.agents:
            if isinstance(a, Road) or isinstance(a, Traffic_Light):
                self.direction = a.direction
        if len(self.route) == 0:
            self.model.arrived += 1
            self.remove()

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
