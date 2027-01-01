import { Faq } from "../../components/landing/Faq";
import { Features } from "../../components/landing/Features";
import { Hero } from "../../components/landing/Hero";
import { Pricing } from "../../components/landing/Pricing";
import { ProductOverview } from "../../components/landing/ProductOverview";

export default function LandingPage() {
  return (
    <>
      <Hero />
      <Features />
      <ProductOverview />
      <Pricing />
      <Faq />
    </>
  );
}
