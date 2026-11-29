from mesa.discrete_space import CellAgent, FixedAgent

# --- Added: vector (dx, dy) for each street direction. In the grid, y grows
# upwards (row 0 of the map file is the top row, y = height - 1).
DIRECTIONS = {
    "Up": (0, 1),
    "Down": (0, -1),
    "Right": (1, 0),
    "Left": (-1, 0),
}

OPPOSITE = {"Up": "Down", "Down": "Up", "Left": "Right", "Right": "Left"}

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
        # --- Added: the model assigns the destination right after creating the car
        self.destination = None
        self.direction = model.cell_direction(cell.coordinate)
        self.route = []          # Coordinates still to visit
        self.waiting = 0         # Consecutive steps without moving
        self.arrived = False

    def step(self):
        """ 
        Determines the new direction it will take, and then moves
        """
        # --- Added: movement of the car
        if self.arrived or self.destination is None:
            return

        if not self.route:
            self.compute_route()
            if not self.route:
                self.waiting += 1
                return

        next_coord = self.route[0]

        if self.can_enter(next_coord):
            current = self.cell.coordinate
            self.cell = self.model.grid[next_coord]
            self.route.pop(0)
            self.waiting = 0
            self.direction = self.model.move_direction(current, next_coord, self.direction)

            if self.cell.coordinate == self.destination.cell.coordinate:
                self.arrived = True
                self.model.car_arrived(self)
        else:
            self.waiting += 1
            # Congestion: if stuck for too long, look for a route that avoids
            # the cells currently occupied by other cars.
            if self.waiting % self.PATIENCE == 0:
                self.compute_route(avoid_traffic=True)

    # --- Added: steps a car tolerates being stuck before looking for another route
    PATIENCE = 3

    # --- Added
    def compute_route(self, avoid_traffic=False):
        """Ask the model for a path to the destination (A* over the street graph)."""
        path = self.model.find_route(
            self.cell.coordinate, self.destination.cell.coordinate, avoid_traffic
        )
        # The first element of the path is the current cell
        self.route = path[1:] if path else []

    # --- Added
    def can_enter(self, coord):
        """Checks whether the car can move into the cell at coord this step:
        no other car there, and if it is a traffic light it must be green and
        the cell after it must be free (so the car never blocks a crossing)."""
        cell = self.model.grid[coord]

        if any(isinstance(a, Car) for a in cell.agents):
            return False

        light = next((a for a in cell.agents if isinstance(a, Traffic_Light)), None)
        if light is not None:
            if not light.state:
                return False
            if len(self.route) > 1:
                after = self.model.grid[self.route[1]]
                if any(isinstance(a, Car) for a in after.agents):
                    return False
        return True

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
        # --- Added: direction of the street it controls (assigned by the model)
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
