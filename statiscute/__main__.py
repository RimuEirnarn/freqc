from argh import dispatch_commands
from .frequency_table import frequency_table
from .stats import mean, median, median_grouped
from .dataset import build_dataset
from .server import server

if __name__ == "__main__":
    dispatch_commands([frequency_table, mean, median, median_grouped, build_dataset, server])