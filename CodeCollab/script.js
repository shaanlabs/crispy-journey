// Smooth scrolling effect for content rows
document.addEventListener("DOMContentLoaded", () => {
    const contentRows = document.querySelectorAll(".content-row");
  
    const revealOnScroll = () => {
      const windowHeight = window.innerHeight;
      contentRows.forEach(row => {
        const rowTop = row.getBoundingClientRect().top;
        if (rowTop < windowHeight - 100) {
          row.classList.add("visible");
        }
      });
    };
  
    // Initial check
    revealOnScroll();
  
    // Add scroll event listener
    window.addEventListener("scroll", revealOnScroll);
  });
  
  // Smooth page scroll for anchor links (if needed in the future)
  document.querySelectorAll("a[href^='#']").forEach(anchor => {
    anchor.addEventListener("click", function (e) {
      e.preventDefault();
      document.querySelector(this.getAttribute("href")).scrollIntoView({
        behavior: "smooth"
      });
    });
  });