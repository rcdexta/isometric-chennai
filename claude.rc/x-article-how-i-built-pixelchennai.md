# How I built pixelchennai.com with agent.cloud

![One map, from the whole city down to a single street](../launch/article/01-zoom.jpg)

Last week I put all of Greater Chennai into one map you can zoom. It runs from Ennore Port to Mahabalipuram. You can
see every street, every temple tank and every water tank on every terrace. It is called
[Pixel Chennai](https://pixelchennai.com). Since launch, more than 13,000 people visited it. The launch post crossed
286K views.

This post shows how I made it and what went wrong. It also shows how you can make one for your city. The whole
project is now open source.

## It started with a rabbit hole

![It all started with isometriccities.com](../launch/article/00-isometric-cities.jpg)

One evening I found [isometriccities.com](https://isometriccities.com). It is a world map of isometric city maps that
people made. New York is there. So are Seattle, San Francisco, London and Mumbai. I zoomed into city after city. Then I
asked myself one question: where is Chennai?

Chennai is one of my favorite cities. I lived there for many years. So this side project came from nostalgia. It
became my tribute to the city.

## What others use

Before I wrote any code, I read how the other builders made their maps. Most of them use the same three parts:

- Shapes: They render Google's photorealistic 3D tiles from an isometric camera.
  [Isometric NYC](https://cannoneyed.com/projects/isometric-nyc),
  [Isometric Seattle](https://dylanamartin.com/2026/11/11/isometric-seattle.html) and
  [Isometric SF](https://www.justinchavez.com/blog/isometric-sf-how/) all started there.
- Painting: A big image model, such as Nano Banana or GPT Image, paints a few dozen example tiles. Then they train a
  small open model on those examples. That model paints the rest on rented GPUs.
- Viewing: They cut the map into tiles of many zoom levels. A viewer such as OpenSeadragon or Leaflet shows them.
  Cheap storage behind a CDN serves the tiles.

I took a different road for the shapes. Google's 3D mesh is too smooth in Indian cities. You cannot tell one building
from the next. [Isometric Mumbai](https://github.com/flash1405/isometric-mumbai) found the same problem. I also wanted a
map that I can share openly. So Pixel Chennai uses only open data.

## How I made it

### 1. Draw the city plain, from open data

![The drawing is the truth. The AI only paints.](../launch/article/02-drawing-vs-painting.jpg)

The first step has no AI in it. A Python script reads four open datasets:

- Roads and buildings from OpenStreetMap.
- Extra building outlines from Overture, for the buildings that OpenStreetMap does not have.
- Building heights from Google Open Buildings.
- Tree cover from Meta's canopy map.

The script draws all of it as a plain isometric map, at 4 pixels for each meter.

This drawing is the truth. Every building, road and shoreline sits where the data puts it. The drawing even has rough
temple gopurams and lighthouses. When the drawing already has the right shape, the AI paints a landmark much better.

### 2. Pick the painter with one simple test

![One test before 16,000 tiles: do not build on the park](../launch/article/03-model-bakeoff.jpg)

I gave five image models the same tile. It shows a stretch of the Marina with a big empty park. The instruction was
simple: paint it in a rich isometric style, and do not change the layout.

Only Nano Banana 2.1 kept the park a park. The other models built shops on it, added crowds, or lost the detail. That
one test decided the painter.

### 3. Paint 16,000 tiles that agree with each other

![Painting 16,000 tiles that agree where they meet](../launch/article/04-two-passes.jpg)

I cut the city into 16,382 tiles that overlap. If you paint each tile on its own, you get 16,382 different paintings.
You also get a seam between every pair. So the painting happens in two passes:

1. The first pass paints every other tile, like a chessboard. Each tile sees only the plain drawing.
2. The second pass paints the gaps. Each gap tile gets its neighbors' finished art around its edges. So the painting
   continues across every join.

A script checks every tile against the drawing. Did the AI invent water? Did it build on a park? Did it change almost
nothing? Did it copy the style image? If yes, the script paints the tile again. On average each tile needed about two
tries. The whole run cost about $960 on Gemini's batch API.

### 4. Move the painter to my laptop

Nano Banana painted the first version of the map, the one you see today. After that, I did what the other builders do.
I used Nano Banana tiles to teach a smaller open model the style. The model is Qwen-Image-Edit, with a LoRA (a small
add-on that teaches a model one style). It runs on the GPU of my MacBook. It already repaints test tiles of the
city locally, with no API bill. The full city is next.

### 5. Stitch, tile and serve

A script stitches the painted tiles into one image of 621,702 × 439,344 pixels. That is about 270 gigapixels. Then it
cuts the image into small webp tiles at every zoom level. The tiles live on Cloudflare R2.

The viewer is OpenSeadragon. It has search, a strip of places, and labels for areas and main roads. You can switch the
whole interface between English and Tamil.

## What went wrong

![What the AI got wrong](../launch/article/05-what-went-wrong.jpg)

A lot went wrong. The AI almost never loses a building. Its problem is the opposite: it invents things. Also, tiles
disagree where they meet. Here are the four biggest problems:

- The sea kept moving: When a tile is mostly water, the AI gets the shoreline wrong about 80% of the time. It reads
  the pale shallow water as beach. My fix: stop painting water. One plain sea texture now covers all the sea.
- Square patches: Each tile copies the edges of its neighbors. Later, the AI paints a neighbor again, and the copy
  no longer matches. The result is a visible square. Painting more tiles made this worse. New rules in the stitching
  step fixed it.
- The style image leaked: Sometimes the AI pasted parts of its style example into a tile, for example a pink block here and a blue
  bus there. A check now finds these tiles.
- Trains on streets: A Redditor found a whole train on a street with no railway. Fair point.

One lesson came back again and again. More AI does not fix AI mistakes. Rules do.

## Running it on agent.cloud

I did not write this code by hand. I vibe coded it with Claude. On a project this big, the AI is going to slop. What
made it work was a place where an agent can ship, with guardrails.

![The app's pipeline on agent.cloud](../launch/article/08-agentcloud-pipeline.png)

The site runs on [agent.cloud](https://agent.cloud). It is a FastAPI app with Postgres and a background worker. The
guardrails are simple:

- The agent ships each release itself.
- Every release must pass checks before it goes live.
- Only I can set secrets or approve risky changes.

The launch went viral, and the site stayed up. In the first few days the crew shipped more than 50 releases. Some were
speed fixes. Others were new features that people asked for in the replies.

Here are two of my favorites.

### Memory pins

Several people asked to pin a memory to a spot. Now you can. A model checks every memory before it
shows up. One of the first ones reads: "the time when i almost fell of the train but a friend ended up saving my life".

### The map repairs itself

![A visitor reported it. The map fixed itself.](../launch/article/06-self-repair.jpg)

Anyone can press Report on a spot that looks wrong. Then the map does four things on its own:

1. A vision model looks at the spot. It decides whether the painting is really wrong.
2. If it is, the model draws a box around the fault.
3. The painter paints only that box again. The finished art around the box guides it.
4. If the map is no worse than before, the new tiles go live.

No person is in the loop. The invented train is gone. So far, the map repaired nine spots this way.

![Pixel Chennai, in numbers](../launch/article/07-numbers.jpg)

## Make one for your city

Almost every reply asked the same question: can I make this for my city? Yes, you can. The pipeline, the viewer and
the site are all open source:
[github.com/rcdexta/pixelchennai](https://github.com/rcdexta/pixelchennai).

The repo has a file called `STARTER_AGENTS.md`. I wrote it for your coding agent, not for you. It takes the agent
through the whole build. Each step ends with a check. These are the steps:

1. Pick the outline of your area.
2. Set the map projection for your city.
3. Download the open data.
4. Draw the plain map.
5. Rewrite the painter's prompt for your city's streets.
6. Paint a pilot of 50 tiles, and show it to you.
7. Paint the full map.
8. Stitch it, cut the tiles, and put it online.

Open Claude Code, Codex or Cursor in an empty folder. Then paste this:

```
Clone https://github.com/rcdexta/pixelchennai and read STARTER_AGENTS.md.
I want an isometric map of <your city>. Start with one neighborhood,
<a neighborhood you know well>, as a pilot. Ask me before you spend money
or change the map's outline. Show me the pilot before the full run.
```

Some advice before you start:

- Start small: Paint one neighborhood first. The full Chennai run cost about $960. A pilot costs a few dollars.
- Look at it: Open the map and zoom around before you trust any number. I caught most of my mistakes by eye.
- Fix with rules, not more AI: When a whole kind of tile goes wrong, change how you draw or stitch it.
- Credit the data: OpenStreetMap and Overture make this possible. Keep their credit on your map.

Do you want to help with Chennai instead? Press Report on anything that looks wrong, or pin a memory.

Go find your street: [pixelchennai.com](https://pixelchennai.com)

Thank you to everyone who shared the map, found my mistakes, and told me where their house is. Chennai, this one is
for you.
