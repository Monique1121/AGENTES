from mesa.discrete_space import CellAgent, FixedAgent

# Vector (dx, dy) for each street direction. In the grid, y grows upwards
# (row 0 of the map file is the top row, y = height - 1).
DIRECTIONS = {
    "Up": (0, 1),
    "Down": (0, -1),
    "Right": (1, 0),
    "Left": (-1, 0),
}

OPPOSITE = {"Up": "Down", "Down": "Up", "Left": "Right", "Right": "Left"}


class Car(CellAgent):
    """
    Vehicle that drives from a starting point to a destination.

    Each step the car:
      1. Looks at the next cell of its route.
      2. Waits if that cell has another car (no collisions) or a red light.
      3. Recomputes its route if it has been stuck for a few steps (congestion).
      4. Is removed from the simulation when it reaches its destination.
    """

    # Steps a car tolerates being stuck before looking for another route
    PATIENCE = 3

    def __init__(self, model, cell, destination):
        """
        Args:
            model: Model reference for the agent
            cell: The initial position of the car
            destination: Destination agent the car is going to
        """
        super().__init__(model)
        self.cell = cell
        self.destination = destination
        self.direction = model.cell_direction(cell.coordinate)
        self.route = []          # List of coordinates still to visit
        self.waiting = 0         # Consecutive steps without moving
        self.arrived = False
        self.compute_route()

    # ------------------------------------------------------------------ route
    def compute_route(self, avoid_traffic=False):
        """Ask the model for a path to the destination (A* over the street graph)."""
        path = self.model.find_route(
            self.cell.coordinate, self.destination.cell.coordinate, avoid_traffic
        )
        # The first element of the path is the current cell
        self.route = path[1:] if path else []

    # ------------------------------------------------------------------- rules
    def can_enter(self, coord):
        """Checks whether the car can move into the cell at coord this step."""
        cell = self.model.grid[coord]

        if any(isinstance(a, Car) for a in cell.agents):
            return False

        light = next((a for a in cell.agents if isinstance(a, Traffic_Light)), None)
        if light is not None:
            # Entering a light: it must be green and the cell after it must be
            # free, so the car never stays stopped in the middle of a crossing.
            if not light.state:
                return False
            if len(self.route) > 1:
                after = self.model.grid[self.route[1]]
                if any(isinstance(a, Car) for a in after.agents):
                    return False
        return True

    def step(self):
        if self.arrived:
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
            if self.waiting >= self.PATIENCE and self.waiting % self.PATIENCE == 0:
                self.compute_route(avoid_traffic=True)


class Traffic_Light(FixedAgent):
    """
    Traffic light. It inherits the direction of the street where it is placed.

    All lights share the same clock: lights that control vertical traffic and
    lights that control horizontal traffic are never green at the same time,
    so the cars on crossing streets can't collide.
    """

    def __init__(self, model, cell, state=False, timeToChange=10, direction=None):
        """
        Args:
            model: Model reference for the agent
            cell: The initial position of the agent
            state: Whether the traffic light is green (True) or red (False)
            timeToChange: Steps the light stays green during its phase
            direction: Direction of the traffic the light controls
        """
        super().__init__(model)
        self.cell = cell
        self.state = state
        self.timeToChange = timeToChange
        self.direction = direction

    @property
    def axis(self):
        return "vertical" if self.direction in ("Up", "Down") else "horizontal"

    def step(self):
        """Green only while the model's current phase matches this light's axis."""
        self.state = self.model.light_phase() == self.axis


class Destination(FixedAgent):
    """
    Destination agent. Where each car should go.
    """
    def __init__(self, model, cell):
        super().__init__(model)
        self.cell = cell


class Obstacle(FixedAgent):
    """
    Obstacle agent (buildings). Cars can't drive through them.
    """
    def __init__(self, model, cell):
        super().__init__(model)
        self.cell = cell


class Road(FixedAgent):
    """
    Road agent. Determines where the cars can move, and in which direction.
    """
    def __init__(self, model, cell, direction="Left"):
        super().__init__(model)
        self.cell = cell
        self.direction = direction
