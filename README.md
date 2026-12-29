# 9Scrap-GUI

![9Scrap Logo](media/9scrap.png)

A GUI application to display data scraped from 9gag. This project provides a user-friendly interface to visualize and analyze statistics from 9gag content that has been collected through web scraping.

## Overview

9Scrap-GUI is designed to help users explore and understand trends, patterns, and insights from 9gag's vast collection of memes and posts. By scraping data from 9gag and presenting it through an intuitive graphical interface, users can:

- View post statistics and engagement metrics
- Analyze trending topics and categories
- Track post performance over time
- Discover popular content patterns

## Features

- **Data Visualization**: Interactive charts and graphs displaying scraped 9gag data
- **Statistics Dashboard**: Comprehensive overview of post metrics, engagement rates, and trends
- **Category Analysis**: Breakdown of content by different categories and tags
- **Time-based Filtering**: View data from specific time periods
- **Search and Filter**: Find specific posts or content based on various criteria

## How It Works

1. Data is scraped from 9gag using web scraping techniques
2. The collected data is processed and stored
3. The GUI application loads and displays the data in various formats
4. Users can interact with the visualizations to explore the data

## Getting Started

### Prerequisites

- Python 3.9 to 3.12 (Taipy does not support newer versions yet)

If your system has a newer Python, install Python 3.12 next to it, or install [uv](https://docs.astral.sh/uv/) and the launch script will use it to get Python 3.12.

### Quick Start (Linux and macOS)

```bash
git clone https://github.com/NoobyBoy/9Scrap-GUI.git
cd 9Scrap-GUI
./launch.sh
```

The first launch creates a virtual environment in `.venv`, installs the dependencies and downloads the database. Later launches start the application directly. Use the same command every time.

Options are passed to the application, for example to use another port:
```bash
./launch.sh --port 8080
```

### Manual Installation

Use these steps on Windows, or if you prefer not to use the script. Run them from the `9Scrap-GUI` folder.

1. Create a virtual environment with Python 3.12:
   ```bash
   python3.12 -m venv .venv    # Windows: py -3.12 -m venv .venv
   ```

2. Activate it (needed in each new terminal):
   ```bash
   source .venv/bin/activate   # Windows: .venv\Scripts\activate
   ```

3. Install the dependencies:
   ```bash
   pip install --prefer-binary -r requirement.txt
   ```

4. Start the application:
   ```bash
   python main.py
   ```

### Database

The database (190 MB to download, about 300 MB on disk once indexed) is not stored in the repository. It is downloaded automatically the first time you start the application, then updated at startup when your copy is more than a day old. If you are offline, the application uses the copy you already have. After each download, the application indexes the database, which takes a few seconds.

To get the latest version by hand, close the application, activate the virtual environment and run:
```bash
python Database/download.py
```

## Usage

Start the application with `./launch.sh`, or `python main.py` after a manual installation. It opens in your default web browser at `http://127.0.0.1:5000` (the exact address is displayed in the terminal). Press `Ctrl+C` in the terminal to stop it.

| Option | Effect |
|---|---|
| `--port 8080` | Use another port, for example when 5000 is already taken |
| `--no-run-browser` | Do not open the browser automatically |

### Choosing the Period

The **Start date** and **End date** fields apply to the Posts page, the Tags page and the "Most Post" view of the Users page. By default, they cover the 30 days up to yesterday. The orange banner shows the number of posts in the selected period.

- Dates go from April 1, 2025 to yesterday. The first and last days are entirely included.
- Pick dates with the calendar icon. Typing a year by hand is slow, because the statistics are calculated again after each digit.

Long periods take a second or two to calculate the first time. After that, the results are kept in memory until you stop the application.

### Posts

The number of images, animated posts and articles, with a pie chart of their share.

### Tags

- **Most popular**: the most used tags. Posts without tags are not counted. The slider selects the ranks to display (0 to 20 is the top 20), and the list on the right hides tags from the chart.
- **Evolution**: the number of posts over time for one tag.
- **Trends**: the tags that grew or dropped the most, compared to the period of the same length just before. The buttons above the tables choose the ranking:
  - *User score*: how unusual the change in the number of users is. A person who posts the same tag many times counts only once. It is the best choice to find what became popular.
  - *Slope*: the difference in number of posts. It favors the tags that are already big.
  - *Percentage*: the relative change in number of posts. It favors the small tags. A tag that did not exist before shows 100%.

  Slope and Percentage only rank the tags with at least 40 posts in both periods together. The database starts on April 11, 2025, so there is no trend if the period before starts earlier.

### Users

- **Most Post**: the users who posted the most, with the same slider and hide list as the tags.
- **Bot Score**: the activity of one user over the whole database, to help spot automated accounts. It shows the number of posts, the most used tags and categories, the longest streak of days with posts and the highest number of posts in one day. Scroll the list to choose a user. It contains every user with at least 5 posts.
