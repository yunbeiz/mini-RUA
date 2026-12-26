"""Say what done will look like, before the first move. Off unless asked for.

A task arrives as one short sentence, and the scene decides what it means: which thing each word
names here, and where that thing has to end up. specifier(model) returns a function that looks at
the first camera images and writes that down. Pass it to run(spec=...): the lines go under the task,
so the model works towards them and the look at the end (check.py) holds the last images against them.
"""
ASK = """A robot is about to be asked to do this: {task}

These are its camera images now, before it moves. Write down what the scene must look like when the \
task is done, so the robot knows what to aim for and the same cameras can show whether it got there.
- For each thing the task names: which thing in the images it is (its look, and where it is now). \
The task's words may not be the obvious name for it. If several things could be meant, say which one \
and why; if you cannot find it, say so.
- For each: where it has to end up and in what state, as something the cameras can show.
- Where the words leave room (how close, how centred, how far in, how far shut), take the strict \
reading: centred on, fully inside, directly beside and close, fully shut.
- Add nothing the task does not ask for: no pose, no order, nothing about other things in the scene. \
Do not say how to do it.
Reply with one or two plain lines per thing the task names, and nothing else."""

HEAD = ("What done will look like (written from the first images, before anything moved; "
        "if this turns out to misread the scene, the task's own words decide):")


def specifier(model, hints="", system="You read a short instruction to a robot against its camera images "
                                      "and say exactly what the finished scene must show."):
    def spec(task, observation):
        """The task made specific to this scene, as text to put under the task."""
        content = [ASK.format(task=task) + ("\n" + hints if hints else "")] + [part for name, png in observation["images"].items()
                                             for part in (f"Camera {name}:", (name, png))]
        return f"{HEAD}\n{model.chat([{'role': 'user', 'content': content}], system).strip()}"
    return spec
