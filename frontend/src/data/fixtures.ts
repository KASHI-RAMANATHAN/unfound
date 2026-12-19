export type ArchiveType = 'brand' | 'product' | 'event' | 'collection';

export type ArchiveItem = {
  id: string;
  /** Backend UUID when the item came from the API (slug used as `id` for brands/events, UUID for products). */
  uuid?: string;
  type: ArchiveType;
  title: string;
  subtitle: string;
  description: string;
  category: string;
  city: string;
  cityName?: string;
  /** Products only: the verified brand the product belongs to. */
  brandName?: string;
  brandSlug?: string;
  /** Raw availability string from the catalogue, when recorded. */
  availability?: string;
  region?: string;
  country?: string;
  /** Collections only: curated member records in editorial order. */
  collectionItems?: { uuid: string; entityType: string; note?: string | null }[];
  meta: string;
  price?: number;
  currency?: string;
  officialUrl?: string;
  startsAt?: string;
  endsAt?: string;
  /** Events only: lifecycle flags from the catalogue. */
  isCancelled?: boolean;
  isExpired?: boolean;
  timezone?: string;
  venue?: string;
  address?: string;
  ticketUrl?: string;
  sourceUrl?: string;
  sourceAttribution?: string;
  image: string;
  imageAlt: string;
  tags: string[];
};

export const images = {
  street: 'https://images.pexels.com/photos/27411295/pexels-photo-27411295.jpeg?auto=compress&cs=tinysrgb&h=1200&w=1600',
  group: 'https://images.pexels.com/photos/13343508/pexels-photo-13343508.jpeg?auto=compress&cs=tinysrgb&h=1200&w=1600',
  portrait: 'https://images.pexels.com/photos/8898438/pexels-photo-8898438.jpeg?auto=compress&cs=tinysrgb&h=1200&w=900',
  jewellery: 'https://images.pexels.com/photos/25399495/pexels-photo-25399495.jpeg?auto=compress&cs=tinysrgb&h=1200&w=900',
  sari: 'https://images.pexels.com/photos/38826118/pexels-photo-38826118.jpeg?auto=compress&cs=tinysrgb&h=1200&w=900',
  editorial: 'https://images.pexels.com/photos/13056208/pexels-photo-13056208.jpeg?auto=compress&cs=tinysrgb&h=1200&w=1200',
  evening: 'https://images.pexels.com/photos/31823164/pexels-photo-31823164.jpeg?auto=compress&cs=tinysrgb&h=1200&w=1600',
  makeup: 'https://images.pexels.com/photos/8195827/pexels-photo-8195827.jpeg?auto=compress&cs=tinysrgb&h=1200&w=900',
};

export const brands: ArchiveItem[] = [
  {
    id: 'raw-mango', type: 'brand', title: 'Raw Mango', subtitle: 'Cloth, memory, place.',
    description: 'A conversation between the handloom and the present tense. Raw Mango works with Indian textiles without making a museum of them.',
    category: 'Clothing', city: 'DEL', meta: 'EST. 2008 / NEW DELHI', image: images.sari, imageAlt: 'Black and white editorial portrait in draped fabric', tags: ['Textile', 'Quiet luxury', 'Handloom'],
  },
  {
    id: 'norblack-norwhite', type: 'brand', title: 'NorBlack NorWhite', subtitle: 'A colour problem, solved.',
    description: 'Founded between New Delhi and Vancouver, the label treats streetwear as a living archive — loud, researched, and made for movement.',
    category: 'Streetwear', city: 'DEL', meta: 'EST. 2010 / NEW DELHI', image: images.group, imageAlt: 'Fashion group outside a city building', tags: ['Streetwear', 'Print', 'Diaspora'],
  },
  {
    id: 'misho', type: 'brand', title: 'Misho', subtitle: 'Sculpture for the body.',
    description: 'A jewellery studio by Suhani Parekh where familiar forms get bent, enlarged, and made slightly strange.',
    category: 'Jewellery', city: 'MUM', meta: 'EST. 2016 / MUMBAI', image: images.jewellery, imageAlt: 'Editorial portrait with statement necklace', tags: ['Sculptural', 'Gold', 'Objects'],
  },
  {
    id: 'jaywalking', type: 'brand', title: 'Jaywalking', subtitle: 'The city is the studio.',
    description: 'A Delhi label with a loose grip on categories. Denim, tailoring, and the occasional beautiful mistake.',
    category: 'Streetwear', city: 'DEL', meta: 'EST. 2016 / NEW DELHI', image: images.street, imageAlt: 'Woman in tailored fashion against an urban building', tags: ['Denim', 'Tailoring', 'Delhi'],
  },
];

export const products: ArchiveItem[] = [
  { id: 'misho-orbit-earrings', type: 'product', title: 'Orbit Earrings', subtitle: 'Misho', description: 'A small orbit in polished brass. Made to sit slightly off-centre.', category: 'Jewellery', city: 'MUM', meta: 'BRASS / ONE SIZE', price: 4800, image: images.jewellery, imageAlt: 'Gold jewellery editorial close-up', tags: ['Jewellery', 'Statement'] },
  { id: 'norblack-camp-shirt', type: 'product', title: 'Camp Shirt / Indigo', subtitle: 'NorBlack NorWhite', description: 'Printed cotton, cut loose. A shirt for the days that do not need a plan.', category: 'Clothing', city: 'DEL', meta: 'COTTON / UNISEX', price: 3900, image: images.group, imageAlt: 'Group in colorful contemporary fashion', tags: ['Streetwear', 'Print'] },
  { id: 'jaywalking-denim', type: 'product', title: 'Double Waist Denim', subtitle: 'Jaywalking', description: 'A familiar five-pocket jean with a second waist and a good reason to look twice.', category: 'Denim', city: 'DEL', meta: 'DENIM / S–XL', price: 7200, image: images.street, imageAlt: 'Contemporary urban fashion portrait', tags: ['Denim', 'Statement'] },
  { id: 'suta-printed-sari', type: 'product', title: 'Monsoon Check Sari', subtitle: 'Suta', description: 'Soft cotton checks with a little weather in them.', category: 'Textile', city: 'MUM', meta: 'COTTON / 5.5M', price: 1850, image: images.sari, imageAlt: 'Draped sari editorial portrait', tags: ['Under 2000', 'Textile'] },
  { id: 'studio-medium-bag', type: 'product', title: 'No. 03 Utility Tote', subtitle: 'Studio Medium', description: 'A practical black tote with the proportions of a small architecture project.', category: 'Objects', city: 'BLR', meta: 'CANVAS / 16L', price: 1600, image: images.editorial, imageAlt: 'Fashion editorial with magazine', tags: ['Under 2000', 'Utility'] },
  { id: 'house-of-masaba-pin', type: 'product', title: 'Chrome Flower Pin', subtitle: 'House of Masaba', description: 'A chrome flower for the lapel, the bag, or the conversation.', category: 'Objects', city: 'MUM', meta: 'METAL / ONE SIZE', price: 1200, image: images.makeup, imageAlt: 'Creative beauty editorial portrait', tags: ['Under 2000', 'Object'] },
];

export const events: ArchiveItem[] = [
  { id: 'sunday-slowdown', type: 'event', title: 'Sunday Slowdown', subtitle: 'The Makers Club', description: 'A low-volume market of small labels, old books, ceramics, and food that is worth standing in line for.', category: 'Market', city: 'MUM', meta: 'SUN 14 DEC / 11:00–20:00', image: images.evening, imageAlt: 'Fashion portrait in a city at dusk', tags: ['Market', 'Free'] },
  { id: 'new-vernacular', type: 'event', title: 'The New Vernacular', subtitle: 'Project 88', description: 'Six young practices looking at what Indian modernism could mean after the white cube.', category: 'Exhibition', city: 'MUM', meta: 'UNTIL 20 DEC / 11:00–19:00', image: images.portrait, imageAlt: 'Monochrome Indian jewellery portrait', tags: ['Exhibition', '₹300'] },
  { id: 'night-market-04', type: 'event', title: 'Night Market 04', subtitle: 'Dastkar', description: 'A night edit of textiles, objects, and regional food in the old school courtyard.', category: 'Flea market', city: 'DEL', meta: 'FRI 19 DEC / 18:00–23:00', image: images.editorial, imageAlt: 'Person holding a magazine on a rustic street', tags: ['Flea market', 'Free'] },
  { id: 'material-study', type: 'event', title: 'Material Study: Clay', subtitle: 'The School of Design', description: 'A one-day workshop with ceramicist Rhea D’Souza. Bring your hands, not your expectations.', category: 'Workshop', city: 'BLR', meta: 'SAT 20 DEC / 10:00–16:00', image: images.jewellery, imageAlt: 'Portrait with sculptural jewellery', tags: ['Workshop', '₹1200'] },
];

export const collections: ArchiveItem[] = [
  { id: 'new-indian-streetwear', type: 'collection', title: 'The New Indian Streetwear Scene', subtitle: 'A moving target.', description: 'There is no single uniform. There are references, reroutes, and a stubborn appetite for making the city look different.', category: 'Fashion', city: 'INDIA', meta: '12 OBJECTS / 06 LABELS', image: images.street, imageAlt: 'Urban editorial fashion portrait', tags: ['Streetwear', 'Essay'] },
  { id: 'jewellery-outside-ordinary', type: 'collection', title: 'Jewellery Outside the Ordinary', subtitle: 'Objects with a point of view.', description: 'The pieces here do not wait for a wedding or a special occasion. They make the occasion.', category: 'Objects', city: 'INDIA', meta: '08 OBJECTS / 05 STUDIOS', image: images.jewellery, imageAlt: 'Statement jewellery portrait', tags: ['Jewellery', 'Objects'] },
  { id: 'under-two-thousand', type: 'collection', title: 'Under ₹2,000', subtitle: 'Good things, sensible prices.', description: 'A useful list for when taste is not the issue. These are small, considered, and less than a dinner for two.', category: 'Edit', city: 'INDIA', meta: '15 OBJECTS / 09 LABELS', image: images.editorial, imageAlt: 'Editorial street portrait with magazine', tags: ['Under 2000', 'Edit'] },
  { id: 'objects-with-character', type: 'collection', title: 'Objects With Character', subtitle: 'The table is never neutral.', description: 'Things that make a room feel inhabited. Ceramic, metal, paper, and the pleasure of a slightly odd shape.', category: 'Design', city: 'INDIA', meta: '18 OBJECTS / 11 STUDIOS', image: images.makeup, imageAlt: 'Editorial beauty portrait', tags: ['Objects', 'Design'] },
];

export const allItems = [...brands, ...products, ...events, ...collections];
