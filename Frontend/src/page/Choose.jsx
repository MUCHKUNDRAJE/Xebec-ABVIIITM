import * as React from "react"

import { Card, CardContent } from "@/components/ui/card"

import { Link } from "react-router-dom"
import {
  Carousel,
  CarouselContent,
  CarouselItem,
  CarouselNext,
  CarouselPrevious,
} from "@/components/ui/carousel"


const Selction= [
    {
       name: "Debate",
       img:'https://i.pinimg.com/736x/ba/f7/9c/baf79c6c32f35b9aecc2dd339e730c18.jpg'
    },
    {
        name:"Group Disscusion",
        img:"https://i.pinimg.com/736x/b1/a9/02/b1a9029d4bca487fda23bdcd07dd3313.jpg"
    }
]




function Home() {
  return (
    <div className="h-screen w-screen bg-blue-100 flex flex-col items-center justify-center">
       
       <h1 className="text-3xl mb-7 inter">Select the Simulation</h1>
      
      <Carousel className=" h-[50vh] w-[100vh]">
        <CarouselContent >
          {Array.from({ length: 2 }).map((_, index) => (
            <CarouselItem key={index} className="h-full w-full flex flex-col items-center justify-center">
              <h1 className="bbh-sans text-zinc-700">{Selction[index].name}</h1>
              <Card>
                <CardContent  className="h-[40vh] w-[90vh]  flex items-center justify-center  rounded-2xl ">
                 <div className="h-60 w-96 bg-red-200 scale-120">
                 <img src={Selction[index].img} alt="" />
                 </div>
                  {/* <span className="text-4xl font-semibold">{index + 1}</span> */}
                </CardContent>
              </Card>
              <Link to={`/${Selction[index].name}`}>
             <button className="px-7 p-2 mt-4 hover:bg-blue-500 hover:text-white font-medium border-2  transition-all rounded-1xl text-sm inter rounded-xl   shadow-sm  bg-white  "> Simulation </button>
              </Link>
            </CarouselItem>
          ))}
        </CarouselContent>
        <CarouselPrevious />
        <CarouselNext />
      </Carousel>
    </div>
  )
}



export default Home