import * as React from "react";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Link, useNavigate } from "react-router-dom";
import {
  Carousel,
  CarouselContent,
  CarouselItem,
  CarouselNext,
  CarouselPrevious,
} from "@/components/ui/carousel";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";

const Selction = [
  {
    name: "Debate",
    img: "https://i.pinimg.com/736x/ba/f7/9c/baf79c6c32f35b9aecc2dd339e730c18.jpg",
  },
  {
    name: "Group Discussion",
    img: "https://i.pinimg.com/736x/b1/a9/02/b1a9029d4bca487fda23bdcd07dd3313.jpg",
  },
];

// Random topic list
const randomTopics = [
  "Artificial Intelligence and Society",
  "Climate Change Impact",
  "Online Education vs Offline",
  "Freedom of Speech in Digital Age",
  "Space Exploration Importance",
];

function Home() {
  const [openTopic, setOpenTopic] = React.useState(false);
  const [openPrep, setOpenPrep] = React.useState(false);
  const [openStance, setOpenStance] = React.useState(false); // New dialog
  const [selected, setSelected] = React.useState(null);
  const [chosenTopic, setChosenTopic] = React.useState("");
  const [prepTime, setPrepTime] = React.useState("");
  const [stance, setStance] = React.useState(""); // New state
  const navigate = useNavigate();

  const handleSimulateClick = (item) => {
    setSelected(item);
    setChosenTopic("");
    setOpenTopic(true);
  };

  const handleRandomTopic = () => {
    const random = randomTopics[Math.floor(Math.random() * randomTopics.length)];
    setChosenTopic(random);
  };

  const handleStartSimulation = () => {
    setOpenTopic(false);
    setOpenPrep(true);
  };

  const handlePrepSelect = (time) => {
    setPrepTime(time);
    setOpenPrep(false);
    setOpenStance(true); // Open stance dialog after prep
  };

  const handleStanceSelect = (choice) => {
    setStance(choice);
    setOpenStance(false);
    // Navigate after stance selection
    navigate(
      `/${selected?.name}?topic=${encodeURIComponent(
        chosenTopic
      )}&prep=${prepTime}&stance=${choice}`
    );
  };

  return (
    <div className="h-screen w-screen bg-blue-100 flex flex-col items-center justify-center">
      <h1 className="text-3xl mb-7 inter">Select the Simulation</h1>

      <Carousel className="h-[50vh] w-[100vh]">
        <CarouselContent>
          {Selction.map((item, index) => (
            <CarouselItem
              key={index}
              className="h-full w-full flex flex-col items-center justify-center"
            >
              <h1 className="bbh-sans text-zinc-700 text-2xl mb-3">
                {item.name}
              </h1>
              <Card>
                <CardContent className="h-[40vh] w-[90vh] flex items-center justify-center rounded-2xl">
                  <div className="h-60 w-96 overflow-hidden rounded-xl shadow-lg">
                    <img
                      src={item.img}
                      alt={item.name}
                      className="h-full w-full object-cover"
                    />
                  </div>
                </CardContent>
              </Card>

              <Button
                onClick={() => handleSimulateClick(item)}
                className="px-7 p-2 mt-4 hover:bg-blue-500 hover:text-white font-medium border-2 transition-all rounded-xl text-sm inter shadow-sm bg-white text-black"
              >
                Simulation
              </Button>
            </CarouselItem>
          ))}
        </CarouselContent>
        <CarouselPrevious />
        <CarouselNext />
      </Carousel>

      {/* --- Dialog 1: Topic Selection --- */}
      <Dialog open={openTopic} onOpenChange={setOpenTopic}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Choose Topic</DialogTitle>
            <DialogDescription>
              Select or enter a topic for <b>{selected?.name}</b>.
            </DialogDescription>
          </DialogHeader>

          <div className="flex flex-col gap-3 mt-4">
            {[
              "Artificial Intelligence and Society",
              "Online Education vs Offline",
              "Space Exploration Importance",
            ].map((topic) => (
              <Button
                key={topic}
                variant="outline"
                className={`${chosenTopic === topic ? "bg-amber-200" : ""} transition-all`}
                onClick={() => setChosenTopic(topic)}
              >
                {topic}
              </Button>
            ))}
          </div>

          <div className="mt-6 flex flex-col gap-3">
            <Button variant="secondary" onClick={handleRandomTopic}>
              🎲 Random Topic
            </Button>

            <Input
              placeholder="Enter your own topic..."
              value={chosenTopic.startsWith("🎲") ? "" : chosenTopic}
              onChange={(e) => setChosenTopic(e.target.value)}
            />
          </div>

          <DialogFooter className="mt-6">
            <Button disabled={!chosenTopic.trim()} onClick={handleStartSimulation}>
              Next
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* --- Dialog 2: Preparation Time Selection --- */}
      <Dialog open={openPrep} onOpenChange={setOpenPrep}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Preparation Time</DialogTitle>
            <DialogDescription>
              How much time do you need before starting your simulation?
            </DialogDescription>
          </DialogHeader>

          <div className="flex flex-col gap-3 mt-4">
            {["3 min", "5 min", "10 min", "Start Now"].map((time) => (
              <Button
                key={time}
                variant="outline"
                className={`${prepTime === time ? "bg-blue-200" : ""} transition-all`}
                onClick={() => handlePrepSelect(time)}
              >
                {time}
              </Button>
            ))}
          </div>
        </DialogContent>
      </Dialog>

      {/* --- Dialog 3: Agree or Favor Selection --- */}
      <Dialog open={openStance} onOpenChange={setOpenStance}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Choose Your Option</DialogTitle>
            <DialogDescription>
              Are you Favor and Against for the simulation topic.
            </DialogDescription>
          </DialogHeader>

          <div className="flex flex-col gap-3 mt-4">
            {[ "Favor" , "Against"].map((choice) => (
              <Button
                key={choice}
                variant="outline"
                className={`${stance === choice ? "bg-green-200" : ""} transition-all`}
                onClick={() => handleStanceSelect(choice)}
              >
                {choice}
              </Button>
            ))}
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}

export default Home;
